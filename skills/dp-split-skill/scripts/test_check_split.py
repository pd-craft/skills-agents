"""Tests for check-split.py (unittest). Run from the skill dir:
python3 -m unittest discover -s scripts -p 'test_*.py'
"""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CS = os.path.join(HERE, "check-split.py")

TINY = """---
name: tiny
description: Tiny fixture skill.
---

# Tiny

Input: $ARGUMENTS

## Step 1 — Alpha

Alpha line one.
Alpha line two, see below.

## Step 2 — Beta

Beta line one.
Beta line two.

## Guidelines

Keep it short.
"""
L = TINY.splitlines(keepends=True)
SKILL_P = "${CLAUDE_SKILL_DIR}/"
TARGET = "skills/tiny/SKILL.md"


def load_module():
    spec = importlib.util.spec_from_file_location("cs", CS)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(*args, cwd=None, env=None):
    return subprocess.run([sys.executable, CS, *args], capture_output=True, text=True, cwd=cwd,
                          env={**os.environ, **(env or {})})


def git(cwd, *args):
    r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def accept_warns(wd):
    out = run("verify", wd).stdout
    warns = [x for x in out.splitlines() if x.startswith("WARN")]
    write(os.path.join(wd, "04-verify.txt"), out + "".join(f"accepted: {w} — fixture\n" for w in warns))
    return warns


def approve(wd):
    """Phases 01 and 02 done, owner gate not required: build may write."""
    write(os.path.join(wd, "01-inventory.md"), "STATUS: done\nVERDICT: split\n")
    write(os.path.join(wd, "02-design.md"), "STATUS: done\n")
    design = hashlib.sha256(b"STATUS: done\n").hexdigest()
    write(os.path.join(wd, "02-approval.md"), f"STATUS: not-required\nDESIGN: {design}\n")


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8", newline="") as f:
        f.write(text)


def read(path):
    with open(path, encoding="utf8", newline="") as f:
        return f.read()


def happy(tmp, wd, router=TARGET, base="skills/tiny", sub="parts/", prefix=SKILL_P):
    p = prefix + sub
    glue = {
        "rules.md": f"## Parts\n\nState: python3 {prefix}scripts/split-state.py {p}parts.tsv\n\n",
        "ix1.md": f"## Part 1 — {p}01-alpha.md\n",
        "ix2.md": f"## Part 2 — {p}02-beta.md\n",
        "h1.md": "<!-- LLM-PRIMARY: /tiny part 1 of 2 -->\n",
        "f1.md": "End of part 1.\n",
        "h2.md": "<!-- LLM-PRIMARY: /tiny part 2 of 2 -->\n",
        "f2.md": "End of part 2.\n",
    }
    for name, text in glue.items():
        write(os.path.join(wd, "glue", name), text)
    g = lambda n: {"glue": f"glue/{n}.md"}  # noqa: E731
    b = lambda i, dup=False: {"block": i, "dup": True} if dup else {"block": i}  # noqa: E731
    cov = {
        "schema": 2,
        "root": tmp,
        "layout": {"router": router, "parts_dir": f"{base}/{sub}".rstrip("/"), "refs_dir": None,
                   "pointer_prefixes": [{"prefix": prefix, "base": base}]},
        "frontmatter_add": [],
        "blocks": [{"id": "B1", "start": 5, "end": 9}, {"id": "H1", "start": 10, "end": 10},
                   {"id": "S1", "start": 11, "end": 14}, {"id": "H2", "start": 15, "end": 15},
                   {"id": "S2", "start": 16, "end": 19}, {"id": "B4", "start": 20, "end": 22}],
        "files": [
            {"path": router, "role": "router",
             "items": [b("B1"), g("rules"), g("ix1"), b("H1", True), g("ix2"), b("H2", True), b("B4")]},
            {"path": f"{base}/{sub}01-alpha.md", "role": "part", "items": [g("h1"), b("H1"), b("S1"), g("f1")]},
            {"path": f"{base}/{sub}02-beta.md", "role": "part", "items": [g("h2"), b("H2"), b("S2"), g("f2")]},
        ],
        "incoming": [{"from": "x.json:1", "kind": "heading", "target": router, "heading": "## Step 2 — Beta"}],
        "table": {"path": f"{base}/{sub}parts.tsv", "script": f"{base}/scripts/split-state.py", "name": "tiny",
                  "record": "git:tiny-run", "locate": None, "loops": [],
                  "rows": [{"part": f"{base}/{sub}01-alpha.md", "refs": [], "check": "true"},
                           {"part": f"{base}/{sub}02-beta.md", "refs": [], "check": "true"}]},
        "transforms": [],
    }
    save_cov(wd, cov)
    return cov


def save_cov(wd, cov):
    write(os.path.join(wd, "coverage.json"), json.dumps(cov, indent=1, ensure_ascii=False))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = self.new_tmp()

    def new_tmp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return os.path.realpath(d.name)

    def make(self, tmp, rel=TARGET, text=TINY):
        path = os.path.join(tmp, rel)
        write(path, text)
        return path

    def init(self, tmp, target, *extra):
        r = run("init", target, "--repo", tmp, *extra)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def prepare(self, tmp=None, **kw):
        tmp = tmp or self.tmp
        router = kw.get("router", TARGET)
        target = self.make(tmp, router, kw.pop("text", TINY))
        wd = self.init(tmp, target, "--threshold", "10")["workdir"]
        approve(wd)
        return wd, happy(tmp, wd, **kw)

    def built(self, tmp=None, **kw):
        wd, cov = self.prepare(tmp, **kw)
        r = run("build", wd)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return wd, cov

    def rebuild_verify(self, wd, cov):
        save_cov(wd, cov)
        r = run("build", wd)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return run("verify", wd)

    def state(self, tmp, target):
        r = run("state", target, "--repo", tmp)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)


class TestInit(Base):
    def test_t1_init_skill(self):
        target = self.make(self.tmp)
        out = self.init(self.tmp, target, "--threshold", "10")
        for k, v in {"kind": "skill", "name": "tiny", "fm_end": 4, "lines": 22, "verdict": "split"}.items():
            self.assertEqual(out[k], v, k)
        wd = out["workdir"]
        self.assertTrue(os.path.basename(wd).startswith("split-tiny-"))
        self.assertEqual(os.path.dirname(wd), os.path.join(self.tmp, "docs", "tmp"))
        self.assertEqual(read(os.path.join(wd, "00-original.md")), TINY)
        self.assertEqual(read(os.path.join(self.tmp, "docs", "tmp", ".gitignore")), "*\n")
        m = json.loads(read(os.path.join(wd, "01-measure.json")))
        self.assertEqual([e["line"] for e in m["substitution"]], [8])
        self.assertIn((13, "below"), [(e["line"], e["word"]) for e in m["relative_wording"]])
        self.assertEqual([e["line"] for e in m["sections"]], [6, 10, 15, 20])

    def test_t1b_stamp_is_utc(self):
        target = self.make(self.tmp)
        r = run("init", target, "--repo", self.tmp, env={"TZ": "Etc/GMT-5"})
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        m = re.search(r"-(\d{8}-\d{4})$", out["workdir"])
        assert m
        stamp = m.group(1)
        self.assertEqual(stamp, out["created"][:16].replace("-", "").replace("T", "-").replace(":", ""))

    def test_t1c_relative_wording_once_per_line(self):
        data = b"# T\n\nAs above, and above again.\n"
        m = load_module().measure(data, data.decode().splitlines(), 0)
        self.assertEqual([(e["line"], e["word"]) for e in m["relative_wording"]], [(3, "above")])

    def test_t25_own_router_has_no_stray_expansion(self):
        skill = os.path.dirname(HERE)
        with open(os.path.join(skill, "SKILL.md"), "rb") as f:
            data = f.read()
        lines = data.decode().splitlines()
        mod = load_module()
        hits = mod.measure(data, lines, mod.find_fm_end(lines))["substitution"]
        kinds = sorted(h["text"].split("(")[0].split(":")[0] for h in hits)
        self.assertEqual(kinds, ["$ARGUMENTS", "Skill dir", "allowed-tools"], hits)
        for dp, _, ns in os.walk(skill):
            for n in [n for n in ns if n.endswith(".md")]:
                with open(os.path.join(dp, n), encoding="utf8") as f:
                    self.assertFalse("!`" in f.read(), os.path.join(dp, n))

    def test_t2_init_command(self):
        body = "".join(L[4:])
        for rel, name in ((".claude/commands/ns/foo.md", "ns:foo"), (".claude/commands/bar.md", "bar")):
            out = self.init(self.tmp, self.make(self.tmp, rel, body), "--threshold", "10")
            self.assertEqual((out["name"], out["kind"], out["fm_end"]), (name, "command", 0))

    def test_t3_unsupported(self):
        paths = [self.make(self.tmp, "notes/x.md"), self.make(self.tmp, ".claude/agents/a.md"),
                 os.path.join(self.tmp, "missing/SKILL.md")]
        for p in paths:
            r = run("init", p, "--repo", self.tmp)
            self.assertEqual(r.returncode, 2, p)
            self.assertTrue("unsupported target" in r.stderr or "not found" in r.stderr, r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "docs", "tmp")))

    def test_t4_threshold_unfinished_new(self):
        target = self.make(self.tmp)
        out = self.init(self.tmp, target)
        self.assertEqual(out["verdict"], "no-split")
        write(os.path.join(out["workdir"], "01-inventory.md"),
              f"STATUS: done\nVERDICT: no-split — body {out['body_chars']} chars\n")
        s = self.state(self.tmp, target)
        self.assertEqual(s["phase"], "stop")
        self.assertIn("init <target> --new --threshold <n>", s["reason"])
        second = self.init(self.tmp, target, "--threshold", "10")["workdir"]
        r = run("init", target, "--repo", self.tmp, "--threshold", "10")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unfinished", r.stderr)
        self.init(self.tmp, target, "--threshold", "10", "--new")
        self.assertTrue(os.path.isfile(os.path.join(second, "ABANDONED")))
        self.assertNotEqual(self.state(self.tmp, target)["workdir"], second)


class TestBuildVerify(Base):
    def test_t5_happy(self):
        target = self.make(self.tmp)
        wd = self.init(self.tmp, target, "--threshold", "10")["workdir"]
        approve(wd)
        happy(self.tmp, wd)
        r = run("build", wd)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(len([x for x in r.stdout.splitlines() if x.startswith("wrote ")]), 5)
        glue = lambda n: read(os.path.join(wd, "glue", n))  # noqa: E731
        exp = ("".join(L[0:9]) + glue("rules.md") + glue("ix1.md") + L[9] + glue("ix2.md") + L[14]
               + "".join(L[19:22]))
        self.assertEqual(read(target), exp)
        v = run("verify", wd)
        self.assertEqual(v.returncode, 0, v.stdout)
        self.assertTrue(v.stdout.splitlines()[-1].endswith("— pass"))
        warns = [x for x in v.stdout.splitlines() if x.startswith("WARN")]
        self.assertEqual(len(warns), 1, warns)
        self.assertTrue(warns[0].startswith("WARN V13") and ":13" in warns[0] and "below" in warns[0], warns)

    def test_t6_reworded(self):
        wd, _ = self.built()
        p = os.path.join(self.tmp, "skills/tiny/parts/02-beta.md")
        write(p, read(p).replace("Beta line one.", "Beta line 1."))
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3)
        self.assertIn("FAIL V1 skills/tiny/parts/02-beta.md", v.stdout)
        self.assertRegex(v.stdout, r"FAIL V4 .*LOST 17")
        self.assertRegex(v.stdout, r"FAIL V4 .*ADDED")

    def test_t7_dropped_block(self):
        wd, cov = self.built()
        cov["files"][0]["items"] = [i for i in cov["files"][0]["items"] if i.get("block") != "B4"]
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3)
        self.assertRegex(v.stdout, r"FAIL V3 .*B4.*unused")
        self.assertRegex(v.stdout, r"FAIL V4 .*LOST 22")

    def test_t8_double_use(self):
        wd, cov = self.built()
        cov["files"][2]["items"].insert(3, {"block": "S1"})
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3)
        self.assertRegex(v.stdout, r"FAIL V3 .*S1.*used 2 times")

    def test_t9_dup_rules(self):
        wd, cov = self.built()
        cov["files"][0]["items"].append({"block": "S1", "dup": True})
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3)
        self.assertRegex(v.stdout, r"FAIL V3 .*dup over 3 lines")
        cov["files"][0]["items"].pop()
        cov["files"][1]["items"].insert(3, {"block": "H2", "dup": True})
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3)
        self.assertRegex(v.stdout, r"FAIL V3 .*dup outside the router")

    def test_t10_substitution(self):
        wd, cov = self.built()
        cov["files"][0]["items"].pop(0)
        cov["files"][1]["items"].insert(0, {"block": "B1"})
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3)
        self.assertRegex(v.stdout, r"FAIL V7 .*line 8")
        lines = ["Run ${CLAUDE_SKILL_DIR}/x", "!`date`", "$1 here", "${IMPL_PLAN}", "CLAUDE_AUTO_X",
                 "awk '{print a$1}'", "x=$$1", "  ```!", "text ```! date ```", "\\$1 escaped", "$(2) and $1x"]
        hits = load_module().subst_hits(lines)
        self.assertEqual([h["line"] for h in hits], [1, 2, 3, 6, 7, 8, 9, 10])

    def test_t10b_glue_substitution(self):
        wd, cov = self.built()
        write(os.path.join(wd, "glue", "rules.md"), read(os.path.join(wd, "glue", "rules.md"))
              + "Drop lines: `awk '!/^part/ || $2 < k' rec`.\n")
        write(os.path.join(wd, "glue", "h1.md"), "<!-- part 1 -->\nRead with this part: ${CLAUDE_SKILL_DIR}/parts/02-beta.md.\n")
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertRegex(v.stdout, r"FAIL V7 glue/rules\.md:\d+: .*substitution")
        self.assertRegex(v.stdout, r"FAIL V7 glue/h1\.md:2: .*substitution")
        write(os.path.join(wd, "glue", "rules.md"), read(os.path.join(wd, "glue", "rules.md")).replace("$2", "$(2)"))
        write(os.path.join(wd, "glue", "h1.md"), "<!-- part 1 -->\n")
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 0, v.stdout)

    def test_t10c_v2_blocks(self):
        wd, cov = self.built()
        cases = [([{"id": "B1", "start": 5, "end": 8}], r"FAIL V2 .*gap at lines 9–9"),
                 ([{"id": "B1", "start": 5, "end": 10}], r"FAIL V2 .*block H1 overlaps lines 10–10"),
                 ([{"id": "B1", "start": 5, "end": 9}, {"id": "B1", "start": 5, "end": 9}], r"FAIL V2 .*duplicate block id B1"),
                 ([{"id": "B1", "start": 5, "end": 9}, {"id": "B4", "start": 20, "end": 21}], r"FAIL V2 .*gap at lines 22–22 \(body end\)")]
        for repl, rx in cases:
            c = json.loads(json.dumps(cov))
            ids = {b["id"] for b in repl}
            c["blocks"] = [b for b in c["blocks"] if b["id"] not in ids] + repl
            save_cov(wd, c)
            v = run("verify", wd)
            self.assertEqual(v.returncode, 3, (repl, v.stdout))
            self.assertRegex(v.stdout, rx)

    def test_t11_unresolved_pointer(self):
        wd, cov = self.built()
        write(os.path.join(wd, "glue", "see.md"), "See ${CLAUDE_SKILL_DIR}/parts/03-gamma.md.\n")
        cov["files"][0]["items"].append({"glue": "glue/see.md"})
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3)
        self.assertRegex(v.stdout, r"FAIL V8 .*parts/03-gamma\.md")

    def test_t12_orphan_and_stray(self):
        wd, cov = self.built()
        write(os.path.join(wd, "glue", "rules.md"), f"## Parts\n\n1. Read {SKILL_P}parts/01-alpha.md first.\n\n")
        cov["files"][0]["items"] = [{"block": "B1"}, {"glue": "glue/rules.md"}, {"glue": "glue/ix1.md"},
                                    {"block": "H1", "dup": True}, {"block": "H2", "dup": True}, {"block": "B4"}]
        cov["table"]["rows"] = cov["table"]["rows"][:1]
        v = self.rebuild_verify(wd, cov)
        self.assertRegex(v.stdout, r"FAIL V9 .*02-beta\.md.*orphan|FAIL V9 .*orphan.*02-beta\.md")

    def test_t12b_strays_only_from_an_earlier_build(self):
        wd, cov = self.built()
        write(os.path.join(self.tmp, "skills/tiny/parts/99-old.md"), "pre-existing\n")
        write(os.path.join(self.tmp, "skills/tiny/refs/ornith.md"), "pre-existing\n")
        git(self.tmp, "init", "-q")
        git(self.tmp, "add", "skills/tiny/parts/99-old.md", "skills/tiny/refs/ornith.md")
        cov["layout"]["refs_dir"] = "skills/tiny/refs"
        v = self.rebuild_verify(wd, cov)
        self.assertNotIn("V9", v.stdout)
        for name in ("rules.md", "ix2.md"):
            p = os.path.join(wd, "glue", name)
            write(p, read(p).replace("02-beta.md", "02-gamma.md"))
        cov["files"][2]["path"] = "skills/tiny/parts/02-gamma.md"
        cov["table"]["rows"][1]["part"] = "skills/tiny/parts/02-gamma.md"
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertRegex(v.stdout, r"FAIL V9 skills/tiny/parts/02-beta\.md: stray")
        self.assertNotIn("99-old", v.stdout)
        self.assertNotIn("ornith", v.stdout)

    def test_t12c_no_overwrite_of_a_file_no_build_wrote(self):
        target = self.make(self.tmp)
        wd = self.init(self.tmp, target, "--threshold", "10")["workdir"]
        approve(wd)
        happy(self.tmp, wd)
        old = os.path.join(self.tmp, "skills/tiny/parts/02-beta.md")
        write(old, "PRE-EXISTING — must survive\n")
        r = run("build", wd)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("would overwrite a file no build wrote: skills/tiny/parts/02-beta.md", r.stderr)
        self.assertEqual(read(old), "PRE-EXISTING — must survive\n")
        self.assertEqual(read(target), TINY)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "skills/tiny/parts/01-alpha.md")))
        os.remove(old)
        self.assertEqual(run("build", wd).returncode, 0)
        self.assertEqual(run("build", wd).returncode, 0)

    def test_t13b_claude_var_in_command_router_glue(self):
        kw = {"router": ".claude/commands/tiny.md", "base": "docs/tiny", "prefix": "docs/tiny/"}
        for tmp, kind_fails in ((self.new_tmp(), True), (self.new_tmp(), False)):
            wd, cov = self.built(tmp, **(kw if kind_fails else {}))
            write(os.path.join(wd, "glue", "see.md"), "Skill dir: ${CLAUDE_SKILL_DIR}.\n")
            cov["files"][0]["items"].append({"glue": "glue/see.md"})
            v = self.rebuild_verify(wd, cov)
            self.assertEqual("FAIL V7 glue/see.md:1" in v.stdout, kind_fails, v.stdout)

    def test_t13_parts_under_commands(self):
        wd, _ = self.built(router=".claude/commands/tiny.md", base=".claude/commands/tiny",
                           prefix=".claude/commands/tiny/")
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertRegex(v.stdout, r"FAIL V9 .*commands")
        tmp = self.new_tmp()
        wd, _ = self.built(tmp, router=".claude/commands/tiny/SKILL.md", base=".claude/commands/tiny", sub="")
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertRegex(v.stdout, r"FAIL V9 .*commands")
        self.assertNotIn("WARN V9", v.stdout)

    def test_t14_frontmatter(self):
        wd, cov = self.built()
        cov["frontmatter_add"] = ["model: haiku"]
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3)
        self.assertRegex(v.stdout, r"FAIL V10 .*only name: may be added")
        cov["frontmatter_add"] = ["name: tiny2"]
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 0, v.stdout)

    def test_t15_budgets(self):
        wd, cov = self.built()
        cases = [({"read_budget_bytes": 50}, 3, "FAIL V6", 2), ({"router_max_bytes": 100}, 3, "FAIL V6", 1),
                 ({"router_warn_bytes": 50}, 0, "WARN V6", 1), ({"part_warn_bytes": 50}, 0, "WARN V6", 2)]
        for allow, code, tag, n in cases:
            cov["allow"] = allow
            save_cov(wd, cov)
            v = run("verify", wd)
            self.assertEqual(v.returncode, code, (allow, v.stdout))
            self.assertEqual(len([x for x in v.stdout.splitlines() if x.startswith(tag)]), n, (allow, v.stdout))

    def test_t16_incoming_heading(self):
        wd, cov = self.built()
        self.assertEqual(run("verify", wd).returncode, 0)
        cov["files"][0]["items"] = [i for i in cov["files"][0]["items"]
                                    if i.get("block") != "H2" and i.get("glue") != "glue/ix2.md"]
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3)
        self.assertRegex(v.stdout, r"FAIL V11 .*## Step 2 — Beta")

    def test_t17_file_relative(self):
        text = TINY.replace("Alpha line one.", "Alpha uses FORMAT.md (this dir).")
        self.make(self.tmp, "skills/tiny/FORMAT.md", "# Format\n")
        wd, _ = self.built(text=text)
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3)
        self.assertRegex(v.stdout, r"FAIL V12 .*FORMAT\.md")
        tmp = self.new_tmp()
        self.make(tmp, "skills/tiny/FORMAT.md", "# Format\n")
        git(tmp, "init", "-q")
        git(tmp, "add", "skills/tiny/FORMAT.md")
        wd, _ = self.built(tmp, text=text, sub="")
        v = run("verify", wd)
        self.assertEqual(v.returncode, 0, v.stdout)

    def test_t18_glue_copies_original(self):
        wd, cov = self.built()
        write(os.path.join(wd, "glue", "f1.md"), "Alpha line two, see below.\n")
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3)
        self.assertIn("FAIL V5", v.stdout)
        write(os.path.join(wd, "glue", "f1.md"), "End of part 1.\n")
        write(os.path.join(wd, "glue", "h1.md"), "".join(f"<!-- glue {c} -->\n" for c in "abcde"))
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 0, v.stdout)
        self.assertIn("WARN V5", v.stdout)
        self.assertIn("6 glue lines (over 5)", v.stdout)

    def test_t48_v5_five_glue_lines(self):
        wd, cov = self.built()
        write(os.path.join(wd, "glue", "h1.md"), "".join(f"<!-- glue {c} -->\n" for c in "abcd"))
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 0, v.stdout)
        self.assertNotIn("WARN V5", v.stdout)

    def test_t19_warnings_only(self):
        wd, cov = self.built()
        v = run("verify", wd)
        self.assertEqual(v.returncode, 0)
        self.assertRegex(v.stdout, r"WARN V13 .*:13.*below")
        cov["files"][1]["items"] = [{"glue": "glue/h1.md"}, {"block": "S1"}, {"block": "H1"}, {"glue": "glue/f1.md"}]
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 0, v.stdout)
        self.assertRegex(v.stdout, r"WARN V14 skills/tiny/parts/01-alpha\.md")

    def test_t20_bad_input(self):
        target = self.make(self.tmp)
        wd = self.init(self.tmp, target, "--threshold", "10")["workdir"]
        approve(wd)

        def bad_json(c):
            write(os.path.join(wd, "coverage.json"), "{")

        def unknown_block(c):
            c["files"][0]["items"].append({"block": "B9"})
            save_cov(wd, c)

        def missing_glue(c):
            os.remove(os.path.join(wd, "glue", "f2.md"))

        def no_newline(c):
            write(os.path.join(wd, "glue", "f2.md"), "End of part 2.")

        for breaker in (bad_json, unknown_block, missing_glue, no_newline):
            breaker(happy(self.tmp, wd))
            for cmd in ("build", "verify"):
                r = run(cmd, wd)
                self.assertEqual(r.returncode, 2, (breaker.__name__, cmd, r.stdout))
                self.assertIn("check-split:", r.stderr)
            self.assertEqual(read(target), TINY)
            self.assertFalse(os.path.exists(os.path.join(self.tmp, "skills/tiny/parts")))

    def test_t21_outside_root(self):
        target = self.make(self.tmp)
        wd = self.init(self.tmp, target, "--threshold", "10")["workdir"]
        approve(wd)
        for bad in ("../evil.md", "/abs.md"):
            cov = happy(self.tmp, wd)
            cov["files"][1]["path"] = bad
            save_cov(wd, cov)
            self.assertEqual(run("build", wd).returncode, 2, bad)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "..", "evil.md")))

    def test_t21b_no_write_through_a_linked_dir(self):
        shared = self.new_tmp()
        live = self.make(shared)
        os.makedirs(os.path.join(self.tmp, ".claude", "skills"))
        os.symlink(os.path.join(shared, "skills", "tiny"), os.path.join(self.tmp, ".claude", "skills", "tiny"))
        router = ".claude/skills/tiny/SKILL.md"
        wd = self.init(self.tmp, os.path.join(self.tmp, router), "--threshold", "10")["workdir"]
        approve(wd)
        happy(self.tmp, wd, router=router, base=".claude/skills/tiny")
        for cmd in ("build", "verify"):
            r = run(cmd, wd)
            self.assertEqual(r.returncode, 2, (cmd, r.stdout))
            self.assertIn("through a symlink", r.stderr)
        self.assertEqual(read(live), TINY)
        self.assertFalse(os.path.exists(os.path.join(shared, "skills", "tiny", "parts")))
        self.assertEqual(self.state(self.tmp, os.path.join(self.tmp, router))["phase"], "03")
        happy(os.path.join(self.tmp, ".claude", "skills", "tiny"), wd, router="SKILL.md", base=".")
        r = run("build", wd)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("through a symlink", r.stderr)
        self.assertEqual(read(live), TINY)

    def test_t30_build_waits_for_the_owner_gate(self):
        target = self.make(self.tmp)
        wd = self.init(self.tmp, target, "--threshold", "10")["workdir"]
        happy(self.tmp, wd)
        r = run("build", wd)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("01-inventory.md", r.stderr)
        approve(wd)
        write(os.path.join(wd, "02-approval.md"), "STATUS: pending-owner\n")
        r = run("build", wd)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("pending-owner", r.stderr)
        self.assertEqual(read(target), TINY)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "skills/tiny/parts")))


class TestState(Base):
    def test_t22_transitions(self):
        tmp = self.tmp
        target = self.make(tmp)
        st = lambda: self.state(tmp, target)  # noqa: E731
        s = st()
        self.assertEqual((s["phase"], s["workdir"]), ("init", None))
        wd = self.init(tmp, target, "--threshold", "10")["workdir"]
        self.assertEqual(st()["phase"], "01")
        self.assertTrue(st()["read"].endswith(os.path.join("phases", "01-inventory.md")))
        self.assertTrue(os.path.isabs(st()["read"]))
        rec = lambda name, text: write(os.path.join(wd, name), text)  # noqa: E731
        rec("01-inventory.md", "STATUS: done\nVERDICT: split — body 200 chars\n")
        self.assertEqual(st()["phase"], "02")
        rec("02-design.md", "STATUS: done\n")
        self.assertTrue(st()["reason"].endswith("§ 8"), st())
        rec("02-approval.md", "STATUS: pending-owner\n")
        s = st()
        self.assertEqual(s["phase"], "02")
        self.assertIn("pending-owner — § 8", s["reason"])
        design = s["design"]
        for text in ("STATUS: rejected\nno\n", f"STATUS: rejected\nDESIGN: {design}\nno\n"):
            rec("02-approval.md", text)
            s = st()
            self.assertEqual(s["phase"], "02")
            self.assertIn("redo § 1–7", s["reason"])
            self.assertNotIn("§ 8", s["reason"])
        rec("02-approval.md", f"STATUS: rejected\nDESIGN: {'0' * 64}\nno\n")
        self.assertTrue(st()["reason"].endswith("§ 8"), st())
        self.assertEqual(len(design), 64)
        rec("02-approval.md", f"STATUS: approved\nDESIGN: {design}\n")
        self.assertEqual(st()["phase"], "03")
        rec("03-build.md", f"STATUS: done\nDESIGN: {design}\n")
        cov = happy(tmp, wd)
        s = st()
        self.assertEqual(s["phase"], "04")
        self.assertIn("FAIL", s["reason"])
        self.assertEqual(run("build", wd).returncode, 0)
        s = st()
        self.assertEqual(s["phase"], "04")
        self.assertIn("WARN not accepted", s["reason"])
        accept_warns(wd)
        s = st()
        self.assertEqual(s["phase"], "05")
        self.assertEqual(len(s["fingerprint"]), 64)
        rec("05-review.md", f"STATUS: done\nFINGERPRINT: {s['fingerprint']}\n")
        self.assertEqual(st()["phase"], "06")
        rec("glue/f1.md", "End of part one.\n")
        self.assertEqual(run("build", wd).returncode, 0)
        s = st()
        self.assertEqual((s["phase"], s["reason"]), ("05", "fingerprint stale"))
        rec("glue/f1.md", "End of part 1.\n")
        self.assertEqual(self.rebuild_verify(wd, cov).returncode, 0)
        rec("05-review.md", f"STATUS: done\nFINGERPRINT: {st()['fingerprint']}\n")
        self.assertEqual(st()["phase"], "06")
        rec("06-proof.md", "STATUS: partial\n")
        self.assertEqual(st()["reason"], "live run pending")
        rec("06-proof.md", "STATUS: done\n")
        self.assertEqual(st()["phase"], "complete")
        write(target, TINY)
        self.init(tmp, target, "--threshold", "10")

    def test_t26_state_from_worktree(self):
        tmp = self.tmp
        target = self.make(tmp)
        git(tmp, "init", "-q")
        git(tmp, "add", TARGET)
        git(tmp, "commit", "-qm", "x")
        r = run("init", target, "--threshold", "10", cwd=tmp)
        self.assertEqual(r.returncode, 0, r.stderr)
        wd = json.loads(r.stdout)["workdir"]
        wt = os.path.join(tmp, ".claude", "worktrees", "w")
        git(tmp, "worktree", "add", "-q", wt, "-b", "split/tiny")
        for t in (target, TARGET):
            r = run("state", t, cwd=wt)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["workdir"], wd, t)

    def test_t26b_state_from_another_repo(self):
        shared, session = self.tmp, self.new_tmp()
        target = self.make(shared)
        for repo in (shared, session):
            git(repo, "init", "-q")
        r = run("init", target, "--threshold", "10", cwd=shared)
        self.assertEqual(r.returncode, 0, r.stderr)
        wd = json.loads(r.stdout)["workdir"]
        r = run("state", target, cwd=session)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["workdir"], wd)
        r = run("init", target, "--threshold", "10", cwd=session)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("unfinished", r.stderr)

    def test_t27_target_drift(self):
        tmp = self.tmp
        target = self.make(tmp)
        wd = self.init(tmp, target, "--threshold", "10")["workdir"]
        write(target, TINY + "late edit\n")
        s = self.state(tmp, target)
        self.assertEqual(s["phase"], "stop")
        self.assertIn("target changed", s["reason"])
        write(target, TINY)
        approve(wd)
        cov = happy(tmp, wd)
        self.assertEqual(run("build", wd).returncode, 0)
        self.assertEqual(self.state(tmp, target)["phase"], "03")
        cov["files"][1]["items"].pop()
        save_cov(wd, cov)
        self.assertEqual(self.state(tmp, target)["phase"], "03")
        write(target, read(target) + "late edit\n")
        s = self.state(tmp, target)
        self.assertEqual(s["phase"], "stop")
        self.assertIn("target changed", s["reason"])

    def test_t28_two_open_dirs(self):
        tmp = self.tmp
        target = self.make(tmp)
        wd = self.init(tmp, target, "--threshold", "10")["workdir"]
        shutil.copytree(wd, wd + "-2")
        s = self.state(tmp, target)
        self.assertEqual(s["phase"], "stop")
        self.assertIn(wd + "-2", s["reason"])
        self.init(tmp, target, "--threshold", "10", "--new")
        s = self.state(tmp, target)
        self.assertEqual(s["phase"], "01")
        self.assertNotIn(s["workdir"], (wd, wd + "-2"))

    def test_t29_redesign_reopens_gate_and_build(self):
        tmp = self.tmp
        target = self.make(tmp)
        wd = self.init(tmp, target, "--threshold", "10")["workdir"]
        rec = lambda name, text: write(os.path.join(wd, name), text)  # noqa: E731
        rec("01-inventory.md", "STATUS: done\nVERDICT: split\n")
        rec("02-design.md", "STATUS: done\nparts: 2\n")
        old = self.state(tmp, target)["design"]
        rec("02-approval.md", f"STATUS: approved\nDESIGN: {old}\n")
        rec("03-build.md", f"STATUS: done\nDESIGN: {old}\n")
        happy(tmp, wd)
        self.assertEqual(run("build", wd).returncode, 0)
        accept_warns(wd)
        self.assertEqual(self.state(tmp, target)["phase"], "05")
        rec("02-design.md", "STATUS: partial\nparts: 3 — phase 04 needs a new boundary\n")
        self.assertEqual(self.state(tmp, target)["phase"], "02")
        rec("02-design.md", "STATUS: done\nparts: 3\n")
        s = self.state(tmp, target)
        self.assertEqual(s["phase"], "02")
        self.assertIn("DESIGN", s["reason"])
        rec("02-approval.md", f"STATUS: approved\nDESIGN: {s['design']}\n")
        s = self.state(tmp, target)
        self.assertEqual(s["phase"], "03")
        self.assertIn("older design", s["reason"])


def jsonl(path, entries):
    write(path, "".join(json.dumps(e) + "\n" for e in entries))


def tool(name, inp, side=False):
    e = {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}}
    if side:
        e["isSidechain"] = True
    return e


STATE_CMD = 'python3 "skills/tiny/scripts/split-state.py" "skills/tiny/parts/parts.tsv"'
SED_02 = tool("Bash", {"command": "sed -n '1,40p' /y/skills/tiny/parts/02-beta.md"})


class TestTrace(Base):
    def entries(self, first_touch=None, content="whole text", boundary=True, attach=True,
                skill=None, extra=(), state="", touch=SED_02):
        pre = [tool("Read", {"file_path": "/x/skills/tiny/parts/01-alpha.md"})]
        bnd = [{"type": "system", "subtype": "compact_boundary", "compactMetadata": {"trigger": "manual"}}]
        skill = skill or {"name": "tiny", "path": "projectSettings:tiny"}
        att = [{"type": "attachment", "attachment": {"type": "invoked_skills", "skills": [{**skill, "content": content}]}}]
        states = [] if state is None else [tool("Bash", {"command": STATE_CMD + state})]
        post = states + [tool("Read", {"file_path": "/x/skills/tiny/parts/01-alpha.md"}, side=True)]
        post += [touch] if touch else []
        if first_touch:
            post.insert(0, tool("Read", {"file_path": first_touch}))
        return pre + (bnd if boundary else []) + (att if attach else []) + list(extra) + ["not json"] + post

    def trace(self, wd, entries, *extra):
        p = os.path.join(self.tmp, "t.jsonl")
        jsonl(p, [e for e in entries if not isinstance(e, str)])
        with open(p, "a", encoding="utf8") as f:
            f.write("{not json\n")
        return run("trace", p, "--workdir", wd, "--expect", "02", "--done", "01", *extra)

    def test_t23_trace(self):
        wd, _ = self.built()
        r = self.trace(wd, self.entries())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("router: whole", r.stdout)
        self.assertIn("verdict: pass", r.stdout)
        r = self.trace(wd, self.entries(first_touch="/x/skills/tiny/parts/01-alpha.md"))
        self.assertEqual(r.returncode, 3, r.stdout)
        marker = "x\n\n[... skill content truncated for compaction; use Read on the skill path]"
        r = self.trace(wd, self.entries(content=marker))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("router: truncated", r.stdout)
        r = self.trace(wd, self.entries(boundary=False))
        self.assertEqual(r.returncode, 2, r.stdout)
        r = self.trace(wd, self.entries(attach=False))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("router: absent", r.stdout)
        r = self.trace(wd, self.entries(skill={"path": "userSettings:tiny"}))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("router: whole", r.stdout)
        r = self.trace(wd, self.entries(skill={"name": "other", "path": "projectSettings:other"}))
        self.assertIn("router: absent", r.stdout)

    def test_t42_trace_restore_router_name(self):
        wd, _ = self.built()
        rest = lambda t: {"type": "attachment", "attachment": {"type": t, "filename": "/x/skills/tiny/parts/01-alpha.md"}}  # noqa: E731
        r = self.trace(wd, self.entries(extra=[rest("file")]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"restore \d+ file skills/tiny/parts/01-alpha\.md part")
        self.assertIn("warn: done part restored: skills/tiny/parts/01-alpha.md", r.stdout)
        r = self.trace(wd, self.entries(extra=[rest("compact_file_reference")]))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"restore \d+ compact_file_reference skills/tiny/parts/01-alpha\.md part")
        self.assertNotIn("warn:", r.stdout)
        dpf = {"name": "dpf.phase", "path": "projectSettings:dpf.phase"}
        r = self.trace(wd, self.entries(skill=dpf), "--router-name", "dpf.phase")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("router: whole (via dpf.phase)", r.stdout)
        r = self.trace(wd, self.entries(), "--router-name", "dpf.phase")
        self.assertIn("router: absent (via dpf.phase)", r.stdout)

    def test_t46_trace_state_call(self):
        wd, _ = self.built()
        r = self.trace(wd, self.entries())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"state \d+ plain")
        r = self.trace(wd, self.entries(state=None))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("no state call after the boundary", r.stdout)
        r = self.trace(wd, self.entries(state=" --done 1"))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("first state call after the boundary is --done", r.stdout)
        r = self.trace(wd, self.entries(state=" --section 'Step 2'"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = self.trace(wd, self.entries(first_touch="/x/skills/tiny/parts/02-beta.md"))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("before the state call", r.stdout)
        r = self.trace(wd, self.entries(state=" --resume --args='x'"))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("first state call after the boundary is --resume", r.stdout)

    def test_t47_trace_restored_expected_without_read(self):
        wd, _ = self.built()
        rest = {"type": "attachment", "attachment": {"type": "file", "filename": "/x/skills/tiny/parts/02-beta.md"}}
        r = self.trace(wd, self.entries(extra=[rest], touch=None))
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("restored", r.stdout)
        self.assertIn("without a Read", r.stdout)
        read02 = tool("Read", {"file_path": "/x/skills/tiny/parts/02-beta.md"})
        r = self.trace(wd, self.entries(extra=[rest], touch=read02))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestRefs(Base):
    def test_t24_refs(self):
        tmp = self.tmp
        target = self.make(tmp)
        wd = self.init(tmp, target, "--threshold", "10")["workdir"]
        files = {"a.md": "see skills/tiny/SKILL.md\n", "b.json": '{"anchor": "## Step 2 — Beta"}\n',
                 "c.sh": "cat skills/tiny/$X\n", "d.md": "run /tiny now\n", "g.md": "see /tiny Step 2.\n",
                 "h.py": "# Step 2 alone\n", "i.md": "/tiny Step 21 is not Step 2.5\n",
                 "j.md": "/other Step 2, then run /tiny later\n",
                 "node_modules/e.md": "skills/tiny/SKILL.md\n", "docs/tmp/f.md": "skills/tiny/SKILL.md\n"}
        for rel, text in files.items():
            write(os.path.join(tmp, rel), text)
        os.symlink(tmp, os.path.join(tmp, "loop"))
        r = run("refs", wd)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(read(os.path.join(wd, "01-refs.json")))
        got = sorted((os.path.relpath(h["file"], tmp), h["kind"]) for h in out["hits"])
        self.assertEqual(got, [("a.md", "path"), ("b.json", "heading"), ("c.sh", "dirglob"), ("d.md", "invocation"),
                               ("g.md", "label"), ("i.md", "invocation"), ("j.md", "invocation")])
        self.assertFalse(out["truncated"])
        r = run("refs", wd, "--max", "1")
        self.assertTrue(json.loads(read(os.path.join(wd, "01-refs.json")))["truncated"])
        self.assertIn("TRUNCATED", r.stdout)

    def test_t24b_refs_no_cap_at_2000_and_per_dir(self):
        tmp = self.tmp
        target = self.make(tmp)
        wd = self.init(tmp, target, "--threshold", "10")["workdir"]
        write(os.path.join(tmp, "specs", "old.md"), "see skills/tiny/SKILL.md\n" * 2100)
        write(os.path.join(tmp, "tools", "x.ts"), "// skills/tiny/SKILL.md\n")
        r = run("refs", wd)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(read(os.path.join(wd, "01-refs.json")))
        self.assertFalse(out["truncated"])
        self.assertEqual(len(out["hits"]), 2101)
        base = os.path.basename(tmp)
        self.assertIn(f"{base}/specs: 2100 hits in 1 files", r.stdout)
        self.assertIn(f"{base}/tools: 1 hits in 1 files", r.stdout)


BIG_IN_B1 = TINY.replace("Input: $ARGUMENTS\n\n## Step 1", "Input: $ARGUMENTS\n@big.md\n## Step 1")


def copy(cov):
    return json.loads(json.dumps(cov))


class TestV2(Base):
    def test_t31_own_skill_md_under_5000_bytes(self):
        with open(os.path.join(os.path.dirname(HERE), "SKILL.md"), "rb") as f:
            self.assertLessEqual(len(f.read()), 5000)

    def test_t32_router_budget_whole_file_bytes(self):
        text = TINY.replace("description: Tiny fixture skill.", "description: " + "é" * 300)
        wd, cov = self.built(text=text)
        mod = load_module()
        ctx = mod.load(wd)
        n = len(mod.compose(ctx, mod.router_file(ctx)))
        body_chars = len(mod.dec(mod.compose(ctx, mod.router_file(ctx))[len(mod.frontmatter(ctx)):]))
        self.assertLess(body_chars, n - 1)
        cov["allow"] = {"router_max_bytes": n - 1}
        save_cov(wd, cov)
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertRegex(v.stdout, rf"FAIL V6 skills/tiny/SKILL\.md: {n} bytes")

    def test_t33_import_bytes_count(self):
        write(os.path.join(self.tmp, "big.md"), "x" * 5999 + "\n")
        wd, _ = self.built(text=BIG_IN_B1)
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertRegex(v.stdout, r"FAIL V6 skills/tiny/SKILL\.md: \d+ bytes \(frontmatter and 6000 bytes of @ imports")

    def test_t34_import_in_part(self):
        wd, _ = self.built(text=TINY.replace("Alpha line one.", "@big.md"))
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertRegex(v.stdout, r"FAIL V15 skills/tiny/parts/01-alpha\.md: @-import line 12")

    def test_t35_transform(self):
        write(os.path.join(self.tmp, "big.md"), "big\n")
        wd, cov = self.prepare(text=BIG_IN_B1)
        cov["blocks"][0]["end"] = 8
        cov["blocks"].insert(1, {"id": "T1", "start": 9, "end": 9})
        ref = "skills/tiny/refs/big.md"
        cov["transforms"] = [{"line": 9, "kind": "import-to-ref", "refs": [ref]}]
        cov["layout"]["refs_dir"] = "skills/tiny/refs"
        write(os.path.join(wd, "glue", "refbig.md"), "<!-- LLM-PRIMARY: /tiny shared text — big; read by parts 1. -->\nbig\n")
        cov["files"].append({"path": ref, "role": "ref", "items": [{"glue": "glue/refbig.md"}]})
        cov["table"]["rows"][0]["refs"] = [ref]
        design = hashlib.sha256(b"STATUS: done\n").hexdigest()
        write(os.path.join(wd, "02-approval.md"), f"STATUS: approved\nDESIGN: {design}\n")
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 0, v.stdout)
        for tag in ("FAIL V3", "FAIL V4", "FAIL V15"):
            self.assertNotIn(tag, v.stdout)
        write(os.path.join(wd, "02-approval.md"), f"STATUS: not-required\nDESIGN: {design}\n")
        v = run("verify", wd)
        self.assertIn("FAIL V15 coverage.json: transforms need the owner's approval: 02-approval.md is not-required", v.stdout)
        write(os.path.join(wd, "02-approval.md"), f"STATUS: approved\nDESIGN: {design}\n")
        c = copy(cov)
        c["table"]["rows"][0]["refs"] = []
        v = self.rebuild_verify(wd, c)
        self.assertRegex(v.stdout, r"FAIL V15 .*no table row")
        c = copy(cov)
        c["files"][0]["items"].insert(1, {"block": "T1"})
        v = self.rebuild_verify(wd, c)
        self.assertIn("FAIL V3 coverage.json: block T1 is a transform", v.stdout)

    def test_t36_import_clause_warn(self):
        wd, _ = self.built(text=TINY.replace("Beta line one.", "auto-imported below — do NOT Read the file"))
        v = run("verify", wd)
        self.assertIn("WARN V15 00-original.md:17", v.stdout)
        m = json.loads(read(os.path.join(wd, "01-measure.json")))
        self.assertEqual([e["line"] for e in m["import_clauses"]], [17])

    def test_t37_table_render(self):
        wd, _ = self.built()
        mod = load_module()
        p = os.path.join(self.tmp, "skills/tiny/parts/parts.tsv")
        with open(p, "rb") as f:
            self.assertEqual(f.read(), mod.render_table(mod.load(wd)))
        t = mod.state_module().parse_table(p)
        self.assertEqual([r["part"] for r in t["rows"]], ["01-alpha.md", "02-beta.md"])
        write(p, read(p) + "# hand edit\n")
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertIn("FAIL V1 skills/tiny/parts/parts.tsv: differs from coverage.json table", v.stdout)

    def test_t38_script_install(self):
        wd, _ = self.built()
        with open(os.path.join(HERE, "split-state.py"), "rb") as f:
            canon = f.read()
        rel = "skills/tiny/scripts/split-state.py"
        p = os.path.join(self.tmp, rel)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), canon)
        write(p, read(p) + "# drift\n")
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertIn(f"FAIL V16 {rel}: missing or differs", v.stdout)
        self.assertEqual(run("build", wd).returncode, 0)
        with open(p, "rb") as f:
            self.assertEqual(f.read(), canon)
        for extra, code, word in (("# other\n", 2, "differs from the canonical"), ("", 0, "kept")):
            tmp = self.new_tmp()
            wd, _ = self.prepare(tmp)
            write(os.path.join(tmp, rel), canon.decode() + extra)
            r = run("build", wd)
            self.assertEqual(r.returncode, code, r.stdout + r.stderr)
            self.assertIn(word, r.stderr if code else r.stdout)

    def test_t39_table_rules(self):
        wd, cov = self.built()
        c = copy(cov)
        c["table"] = None
        self.assertIn("FAIL V16 coverage.json: no table", self.rebuild_verify(wd, c).stdout)
        c = copy(cov)
        c["table"]["rows"].append(dict(c["table"]["rows"][1]))
        self.assertIn("FAIL V16 coverage.json: part skills/tiny/parts/02-beta.md in 2 rows",
                      self.rebuild_verify(wd, c).stdout)
        c = copy(cov)
        c["table"]["rows"] = c["table"]["rows"][:1]
        self.assertRegex(self.rebuild_verify(wd, c).stdout, r"FAIL V9 skills/tiny/parts/02-beta\.md: orphan")
        write(os.path.join(wd, "glue", "rules.md"), f"## Parts\n\nState: python3 {SKILL_P}scripts/split-state.py\n\n")
        self.assertIn("FAIL V16 skills/tiny/SKILL.md: names no table", self.rebuild_verify(wd, cov).stdout)

    def test_t40_secondary_arguments(self):
        cases = (("Scan $ARGUMENTS for x.", 0, "WARN V7"), ("Write $ARGUMENTS verbatim.", 3, "FAIL V7"),
                 ("Use $1 here.", 3, "FAIL V7"))
        for line, code, tag in cases:
            wd, _ = self.built(self.new_tmp(), text=TINY.replace("Alpha line one.", line))
            v = run("verify", wd)
            self.assertEqual(v.returncode, code, (line, v.stdout))
            self.assertIn(f"{tag} skills/tiny/parts/01-alpha.md", v.stdout)

    def test_t41_xml_balance(self):
        text = TINY.replace("Alpha line one.", "<process>").replace("Beta line two.", "</process>")
        wd, _ = self.built(text=text)
        v = run("verify", wd)
        warns = [x for x in v.stdout.splitlines() if x.startswith("WARN V17")]
        self.assertEqual(len(warns), 2, v.stdout)
        self.assertTrue(any("01-alpha.md" in w for w in warns) and any("02-beta.md" in w for w in warns), warns)
        wd, _ = self.built(self.new_tmp(), text=TINY.replace("Alpha line one.", "Pick a <branch> name."))
        self.assertNotIn("V17", run("verify", wd).stdout)

    def test_t43_init_doc(self):
        target = self.make(self.tmp, "docs/x.md")
        out = self.init(self.tmp, target, "--doc", "--threshold", "10")
        self.assertEqual((out["kind"], out["name"]), ("doc", "x"))
        tmp = self.new_tmp()
        r = run("init", self.make(tmp), "--repo", tmp, "--doc")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("--doc is for a plain .md", r.stderr)
        wd = out["workdir"]
        approve(wd)
        cov = happy(self.tmp, wd, router="docs/x.md", base="docs/x", prefix="docs/x/")
        table = cov["table"]
        cov["table"] = None
        self.assertNotIn("V16", self.rebuild_verify(wd, cov).stdout)
        cov["table"] = table
        self.assertIn("FAIL V16 coverage.json: a --doc target has no table", self.rebuild_verify(wd, cov).stdout)

    def test_t44_schema1_refused(self):
        wd, cov = self.built()
        cov["schema"] = 1
        save_cov(wd, cov)
        r = run("verify", wd)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("schema 1", r.stderr)

    def test_t45_schema_table_shape(self):
        wd, cov = self.built()
        cov["table"]["rows"][0]["check"] = "printf 'a\tb'"
        save_cov(wd, cov)
        r = run("verify", wd)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("TAB", r.stderr)


class TestStress(Base):
    """The 2026-11-25 stress-test defects (04-opus-split-skill-v2-stress.md), one test per defect."""

    def test_d3_parts_out_of_original_order_fail(self):
        wd, cov = self.built()
        c = copy(cov)
        c["table"]["rows"].reverse()
        v = self.rebuild_verify(wd, c)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertRegex(v.stdout, r"FAIL V14 skills/tiny/parts/01-alpha\.md: .*original line 10.*row 1")
        c = copy(cov)
        c["files"][1]["items"][1:3], c["files"][2]["items"][1:3] = c["files"][2]["items"][1:3], c["files"][1]["items"][1:3]
        v = self.rebuild_verify(wd, c)
        self.assertRegex(v.stdout, r"FAIL V14 skills/tiny/parts/02-beta\.md")

    def test_d4_original_bound_to_init(self):
        wd, cov = self.built()
        rec = json.loads(read(os.path.join(wd, "00-target.json")))
        self.assertEqual(rec["sha256"], hashlib.sha256(TINY.encode()).hexdigest())
        p = os.path.join(wd, "00-original.md")
        write(p, read(p).replace("Beta line one.", "Beta line ONE."))
        v = self.rebuild_verify(wd, cov)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertIn("FAIL V0 00-original.md: differs from the target init copied", v.stdout)

    def test_d11_stray_file_in_parts_dir(self):
        wd, _ = self.built()
        write(os.path.join(self.tmp, "skills/tiny/parts/04-extra.md"), "# extra\n")
        write(os.path.join(self.tmp, "skills/tiny/parts/kept.md"), "# tracked before the split\n")
        git(self.tmp, "init", "-q")
        git(self.tmp, "add", "skills/tiny/parts/kept.md")
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertIn("FAIL V9 skills/tiny/parts/04-extra.md: stray", v.stdout)
        self.assertNotIn("kept.md", v.stdout)

    def transform(self, ref_text, imported="big\n"):
        write(os.path.join(self.tmp, "big.md"), imported)
        wd, cov = self.prepare(text=BIG_IN_B1)
        cov["blocks"][0]["end"] = 8
        cov["blocks"].insert(1, {"id": "T1", "start": 9, "end": 9})
        ref = "skills/tiny/refs/big.md"
        cov["transforms"] = [{"line": 9, "kind": "import-to-ref", "refs": [ref]}]
        cov["layout"]["refs_dir"] = "skills/tiny/refs"
        write(os.path.join(wd, "glue", "refbig.md"), ref_text)
        cov["files"].append({"path": ref, "role": "ref", "items": [{"glue": "glue/refbig.md"}]})
        cov["table"]["rows"][0]["refs"] = [ref]
        design = hashlib.sha256(b"STATUS: done\n").hexdigest()
        write(os.path.join(wd, "02-approval.md"), f"STATUS: approved\nDESIGN: {design}\n")
        return self.rebuild_verify(wd, cov)

    def test_d12_transform_ref_holds_the_imported_text(self):
        v = self.transform("<!-- LLM-PRIMARY: /tiny shared text — big; read by parts 1. -->\n")
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertIn("FAIL V15 coverage.json: transform line 9: its refs lack 1 lines of big.md", v.stdout)
        self.tmp = self.new_tmp()
        v = self.transform("<!-- head -->\nbig\n", imported="## Index\n\n## Ref 1 — skills/tiny/refs/big.md\n")
        self.assertNotIn("FAIL V15", v.stdout)

    def test_d13_measure_derived_from_the_original(self):
        wd, cov = self.built()
        c = copy(cov)
        c["files"][0]["items"] = [i for i in c["files"][0]["items"] if i.get("block") != "B1"]
        c["files"][1]["items"].insert(1, {"block": "B1"})
        v = self.rebuild_verify(wd, c)
        self.assertIn("FAIL V7 skills/tiny/parts/01-alpha.md", v.stdout)
        m = os.path.join(wd, "01-measure.json")
        write(m, json.dumps({**json.loads(read(m)), "substitution": []}))
        self.assertIn("FAIL V7 skills/tiny/parts/01-alpha.md", run("verify", wd).stdout)

    def test_d14_record_is_git_only(self):
        wd, cov = self.built()
        cov["table"]["record"] = "claude-artifacts/dpf/x/.run"
        save_cov(wd, cov)
        r = run("verify", wd)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("record must be null or git:<name>", r.stderr)

    def test_d16_init_refuses_a_built_router(self):
        self.built()
        r = run("init", os.path.join(self.tmp, TARGET), "--repo", self.tmp, "--new", "--threshold", "10")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("is the router a build of", r.stderr)

    def test_d17_paths_quoted(self):
        with open(os.path.join(os.path.dirname(HERE), "SKILL.md"), encoding="utf8") as f:
            self.assertIn('`<CS>` = `"${CLAUDE_SKILL_DIR}/scripts/check-split.py"`', f.read())
        with open(os.path.join(os.path.dirname(HERE), "refs", "router-template.md"), encoding="utf8") as f:
            t = f.read()
        self.assertIn('python3 "claude-artifacts/dpf-skills/split-state.py" "claude-artifacts/dpf-skills/<name>/parts.tsv"', t)
        self.assertIn('python3 "${CLAUDE_SKILL_DIR}/scripts/split-state.py" "${CLAUDE_SKILL_DIR}/parts/parts.tsv"', t)

    def test_md_sizes(self):
        skill = os.path.dirname(HERE)
        for dp, _, ns in os.walk(skill):
            for n in [n for n in ns if n.endswith(".md")]:
                self.assertLessEqual(os.path.getsize(os.path.join(dp, n)), 12000, n)


class TestPilotFriction(Base):
    """The /dpf.plan pilot (07-opus-split-plan-design.md): QA5 and § Skill friction."""

    def test_qa5_v18_index_resolves_to_its_own_part(self):
        wd, _ = self.built()
        v = run("verify", wd)
        self.assertNotIn("V18", v.stdout)
        text = TINY.replace("Beta line two.\n", "### Step 1 — Alpha, again\n")
        wd, _ = self.built(self.new_tmp(), text=text)
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        fails = [x for x in v.stdout.splitlines() if x.startswith("FAIL")]
        self.assertEqual(len(fails), 1, fails)
        self.assertRegex(fails[0], r"^FAIL V18 skills/tiny/SKILL\.md: --section 'Step 1' .*2 files")

    def test_qa5_v18_wrong_part(self):
        wd, _ = self.built(self.new_tmp(), text=TINY.replace("Alpha line two, see below.\n", "### Step 2\n"))
        v = run("verify", wd)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertRegex(v.stdout, r"FAIL V18 skills/tiny/SKILL\.md: --section 'Step 2' resolves to "
                                   r"skills/tiny/parts/01-alpha\.md, not skills/tiny/parts/02-beta\.md")
        self.assertNotIn("'## Step 2 — Beta'", v.stdout)

    def test_f5_v19_test_f_before_jq(self):
        wd, cov = self.built()
        c = copy(cov)
        c["table"]["rows"][0]["check"] = "test -f out/a.json && jq -e .x out/a.json"
        v = self.rebuild_verify(wd, c)
        self.assertRegex(v.stdout, r"WARN V19 skills/tiny/parts/parts\.tsv: row 1 .*test -s")
        c["table"]["rows"][0]["check"] = "test -s out/a.json && jq -e .x out/a.json"
        v = self.rebuild_verify(wd, c)
        self.assertNotIn("V19", v.stdout)

    def test_f3_refs_no_records(self):
        tmp = self.tmp
        target = self.make(tmp)
        wd = self.init(tmp, target, "--threshold", "10")["workdir"]
        for rel, k in (("specs/001/a.md", 3), ("docs/plans/b.md", 2), ("reviews/c.md", 1), ("tools/x.ts", 1)):
            write(os.path.join(tmp, rel), "see skills/tiny/SKILL.md\n" * k)
        r = run("refs", wd, "--no-records")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(read(os.path.join(wd, "01-refs.json")))
        self.assertEqual([os.path.relpath(h["file"], tmp) for h in out["hits"]], ["tools/x.ts"])
        base = os.path.basename(tmp)
        self.assertEqual(out["records"], {f"{base}/docs": {"hits": 2, "files": 1}, f"{base}/reviews": {"hits": 1, "files": 1},
                                          f"{base}/specs": {"hits": 3, "files": 1}})
        self.assertIn(f"records, not listed: {base}/specs 3 hits in 1 files", r.stdout)
        r = run("refs", wd)
        self.assertEqual(len(json.loads(read(os.path.join(wd, "01-refs.json")))["hits"]), 7)

    def test_skill_md_rules(self):
        with open(os.path.join(os.path.dirname(HERE), "SKILL.md"), encoding="utf8") as f:
            text = f.read()
        self.assertNotIn("!`", text)
        self.assertIn("target changed since init", text)
        self.assertIn("after the merge, a text edit follows the target repo's rule", text)  # F3 W2-09


class TestFixLoop05(Base):
    """Phase-05 review of the /dpf.plan pilot on layout S (05-review-opus.md): table inputs, V20, glue wording."""

    def test_f6_table_inputs_rendered(self):
        wd, cov = self.built()
        c = copy(cov)
        c["table"]["inputs"] = 'cat "$D/in.txt"'
        v = self.rebuild_verify(wd, c)
        self.assertEqual(v.returncode, 0, v.stdout)
        tsv = read(os.path.join(self.tmp, "skills/tiny/parts/parts.tsv"))
        self.assertIn('\ninputs\tcat "$D/in.txt"\n', tsv)
        c["table"]["inputs"] = 3
        save_cov(wd, c)
        r = run("build", wd)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("inputs", r.stderr)

    def test_f5_v20_check_without_freshness(self):
        wd, cov = self.built()
        c = copy(cov)
        c["table"]["rows"][0]["check"] = "test -s out/a.json && jq -e .x out/a.json"
        v = self.rebuild_verify(wd, c)
        self.assertRegex(v.stdout, r'WARN V20 skills/tiny/parts/parts\.tsv: row 1 .*-nt "\$RECORD"')
        self.assertNotIn("row 2", "".join(x for x in v.stdout.splitlines() if "V20" in x))
        c["table"]["rows"][0]["check"] = 'test -s out/a.json && test out/a.json -nt "$RECORD" && jq -e .x out/a.json'
        self.assertNotIn("V20", self.rebuild_verify(wd, c).stdout)
        c["table"]["rows"][0]["check"] = "test -s out/a.json && jq -e .x out/a.json"
        c["table"]["record"] = None
        self.assertNotIn("V20", self.rebuild_verify(wd, c).stdout)

    def test_glue_template_rules(self):
        t = read(os.path.join(os.path.dirname(HERE), "refs", "router-template.md"))
        rules = t.split("## glue/router-rules.md")[1].split("## glue/router-index-head.md")[0]
        for needle in ('-nt "$(git rev-parse --git-path <record>)"',  # 1: only this run's output is checked, not redone
                       "is read where it stands, never run",  # 7: a citation is no --section
                       "[index: , or `/<name> <an Index heading or label>` typed now]",  # 8
                       "`/<name>` typed now with no section named",  # 8
                       "the first turn after a compaction (a `continue` too)",  # F-561
                       "a restored file even shown as a Read) is no evidence",  # F-561
                       "A section run stays one after a compaction: run `<S> --section '<the same heading>'` again, "
                       "the heading the summary's `<S> --section` line names (the record holds no section run).",  # F2, F-990
                       "entered by `<S>`, `--start` or `--resume` (a resume)",  # F-989
                       "Every other full-run entry",  # F2
                       "the user asks to start over → `--restart`, to keep it → `--resume`, in place of `--start`.",  # F1 W2-09
                       "A step a part or another file only cites",  # F8 W2-09
                       "A compaction summary names the next step as `<S>` (`<S> --section '<the heading>'` in a section run), never as step work."):  # F-561 owner: summary directive
            self.assertIn(needle, rules)
        self.assertNotIn("A step a part only cites", rules)
        self.assertNotIn("Text of a finished part", rules)  # F-561
        self.assertNotIn("entered by `<S>` or `--start` (a resume)", rules)  # F-989
        head = t.split("## glue/part-NN-head.md")[1].split("## glue/part-NN-gap")[0]
        self.assertIn("After a compaction this file is no evidence — not even shown whole as a Read — until the state "
                      "command of `<router file>` has run again and printed it", head)  # F-561
        self.assertNotIn("a part's end", rules)  # 16
        self.assertNotIn("a step whose output exists and passes its own check", rules)  # 1
        glue = "".join(b.split("\n```")[0] for b in t.split("```markdown\n")[1:])
        self.assertNotIn("router", re.sub(r"<router (path|file)>", "", glue))  # 18: an original may say "router" for something else
        for needle in ("[re-derive: Entered by a resume, or for one section without these values given:",  # 17c
                       "[carry: Carried from", "[after: , once <", "glue/part-NN-gap-<k>.md"):
            self.assertIn(needle, t)


TREE = "claude-artifacts/dpf-skills"
TREE_SKILL = f"{TREE}/dpf.x"
TREE_ROUTER = f"{TREE_SKILL}/SKILL.md"
TREE_LINK = ".claude/skills/dpf.x"
TREE_TEXT = TINY.replace("name: tiny\n", "disable-model-invocation: true\n")  # S5: no name:, same line count


class TestTreeSkill(Base):
    """Layout S: a skill in a shipped tree (dp-forge `claude-artifacts/dpf-skills`), reached through .claude/skills."""

    def tree(self, tmp=None, text=TREE_TEXT, name="dpf.x"):
        tmp = tmp or self.tmp
        skill, link = f"{TREE}/{name}", f".claude/skills/{name}"
        if not os.path.isdir(os.path.join(tmp, ".git")):
            git(tmp, "init", "-q")
        self.make(tmp, f"{skill}/SKILL.md", text)
        os.makedirs(os.path.join(tmp, ".claude", "skills"), exist_ok=True)
        os.symlink(f"../../{skill}", os.path.join(tmp, link))
        out = self.init(tmp, os.path.join(tmp, link, "SKILL.md"), "--threshold", "10")
        approve(out["workdir"])
        cov = happy(tmp, out["workdir"], router=f"{skill}/SKILL.md", base=skill, sub="", prefix=f"{skill}/")
        cov["layout"].update(tree=TREE, pointer_prefixes=[{"prefix": f"{TREE}/", "base": TREE}])
        cov["table"]["script"] = f"{TREE}/split-state.py"
        write(os.path.join(out["workdir"], "glue", "rules.md"),
              f'## Parts\n\nState: python3 "{TREE}/split-state.py" "{skill}/parts.tsv"\n\n')
        save_cov(out["workdir"], cov)
        return out, cov

    def test_s1_init_on_the_link_records_the_realpath(self):
        out, _ = self.tree()
        self.assertEqual(out["path"], os.path.join(self.tmp, TREE_LINK, "SKILL.md"))
        self.assertEqual(out["realpath"], os.path.join(self.tmp, TREE_ROUTER))
        self.assertEqual((out["kind"], out["name"], out["rel_path"]), ("skill", "dpf.x", TREE_ROUTER))
        self.assertEqual(self.state(self.tmp, f"{TREE_LINK}/SKILL.md")["workdir"], out["workdir"])
        self.assertEqual(self.state(self.tmp, TREE_ROUTER)["workdir"], out["workdir"])

    def test_s2_build_flat_with_one_shared_script(self):
        out, _ = self.tree()
        r = run("build", out["workdir"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sorted(os.listdir(os.path.join(self.tmp, TREE_SKILL))),
                         ["01-alpha.md", "02-beta.md", "SKILL.md", "parts.tsv"])
        with open(os.path.join(self.tmp, TREE, "split-state.py"), "rb") as a, \
                open(os.path.join(HERE, "split-state.py"), "rb") as b:
            self.assertEqual(a.read(), b.read())
        self.assertTrue(os.path.islink(os.path.join(self.tmp, TREE_LINK)))
        v = run("verify", out["workdir"])
        self.assertEqual(v.returncode, 0, v.stdout)
        self.assertEqual([x for x in v.stdout.splitlines() if x.startswith("FAIL")], [])
        out2, _ = self.tree(name="dpf.y")
        r = run("build", out2["workdir"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("kept claude-artifacts/dpf-skills/split-state.py script", r.stdout)

    def test_s3_layout_values_refused(self):
        out, cov = self.tree()
        cases = [
            (("table", "script", f"{TREE_SKILL}/scripts/split-state.py"),
             r"table\.script is .*, must be claude-artifacts/dpf-skills/split-state\.py"),
            (("table", "path", f"{TREE_SKILL}/parts/parts.tsv"),
             r"table\.path is .*, must be claude-artifacts/dpf-skills/dpf\.x/parts\.tsv"),
            (("layout", "parts_dir", f"{TREE_SKILL}/parts"), r"layout\.parts_dir is "),
            (("layout", "refs_dir", f"{TREE_SKILL}/refs"), r"layout\.refs_dir is "),
            ((None, "frontmatter_add", ["name: dpf.x"]), r"frontmatter_add must be \[\]"),
            (("layout", "tree", 7), r"layout\.tree must be a root-relative dir"),
        ]
        for (sec, key, val), pat in cases:
            c = copy(cov)
            (c[sec] if sec else c)[key] = val
            save_cov(out["workdir"], c)
            for cmd in ("build", "verify"):
                r = run(cmd, out["workdir"])
                self.assertEqual(r.returncode, 2, f"{cmd} {key}: {r.stdout}{r.stderr}")
                self.assertRegex(r.stderr, pat)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, TREE_SKILL, "parts.tsv")))

    def test_s4_never_through_the_link(self):
        out, _ = self.tree()
        wd = out["workdir"]
        cov = happy(self.tmp, wd, router=f"{TREE_LINK}/SKILL.md", base=TREE_LINK, sub="", prefix=f"{TREE_LINK}/")
        cov["layout"]["tree"] = ".claude/skills"
        cov["table"]["script"] = ".claude/skills/split-state.py"
        save_cov(wd, cov)
        r = run("build", wd)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("reached through a link", r.stderr)
        self.assertEqual(read(os.path.join(self.tmp, TREE_ROUTER)), TREE_TEXT)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, TREE_SKILL, "01-alpha.md")))

    def test_s5_v7_no_claude_var_in_a_tree_router(self):
        out, cov = self.tree()
        self.assertEqual(run("build", out["workdir"]).returncode, 0)
        write(os.path.join(out["workdir"], "glue", "see.md"), "Skill dir: ${CLAUDE_SKILL_DIR}.\n")
        cov["files"][0]["items"].append({"glue": "glue/see.md"})
        v = self.rebuild_verify(out["workdir"], cov)
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertIn(f"FAIL V7 glue/see.md:1: substitution form in glue of {TREE_ROUTER}", v.stdout)
        tmp = self.new_tmp()
        out, _ = self.tree(tmp, text=TREE_TEXT.replace("Input: $ARGUMENTS\n", "Input: $ARGUMENTS ${CLAUDE_SKILL_DIR}\n"))
        r = run("build", out["workdir"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        v = run("verify", out["workdir"])
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertIn(f"FAIL V7 {TREE_ROUTER}: line 8 has ${{CLAUDE_…}} in a layout.tree router", v.stdout)

    def test_s6_v16_byte_equal_at_the_tree_root(self):
        out, _ = self.tree()
        self.assertEqual(run("build", out["workdir"]).returncode, 0)
        with open(os.path.join(self.tmp, TREE, "split-state.py"), "a", encoding="utf8") as f:
            f.write("# drift\n")
        v = run("verify", out["workdir"])
        self.assertEqual(v.returncode, 3, v.stdout)
        self.assertIn("FAIL V16 claude-artifacts/dpf-skills/split-state.py: missing or differs", v.stdout)

    def test_s7_tree_layout_docs(self):
        skill = os.path.dirname(HERE)
        want = {
            "phases/02-design.md": ["`layout.tree` = `<tree>`", "repo-relative, never `${CLAUDE_SKILL_DIR}`",
                                    "- Pointer form: `${CLAUDE_SKILL_DIR}` only when every reader invokes the file"],
            "phases/01-inventory.md": ["`.claude/skills/dpf.*`"],
            "phases/03-build.md": ["`layout.tree` = `<tree>` for a tree skill"],
            "refs/router-template.md": [
                'python3 "claude-artifacts/dpf-skills/split-state.py" "claude-artifacts/dpf-skills/<name>/parts.tsv"'],
        }
        for rel, needles in want.items():
            text = read(os.path.join(skill, rel))
            for n in needles:
                self.assertIn(n, text, rel)
            self.assertNotIn("claude-artifacts/dpf/split-state.py", text, rel)


if __name__ == "__main__":
    unittest.main()
