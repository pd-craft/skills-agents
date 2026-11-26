"""Tests for split-state.py (unittest). Run from the skill dir:
python3 -m unittest discover -s scripts -p 'test_*.py'
"""
import calendar
import contextlib
import hashlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "split-state.py")
LOCATE = "echo '{\"D\": \"out\"}'"
ROWS = [("01.md", "-", 'test -f "$D/a"'), ("02.md", "r.md", 'test -f "$D/b"'), ("03.md", "-", 'test -f "$D/c"'),
        ("04.md", "-", 'test -f "$D/d"'), ("05.md", "-", 'test -f "$D/e"')]


def load_module():
    spec = importlib.util.spec_from_file_location("split_state", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8") as f:
        f.write(text)


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.repo = os.path.realpath(d.name)
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        for i in range(1, 6):
            write(self.p(f"0{i}.md"), f"# Part {i}\n\n### Step {i} — X\n\nText {i}.\n")
        write(self.p("r.md"), "# Ref\n\nShared.\n")
        self.rec = os.path.join(self.repo, ".git", "demo-run")
        self.branch = subprocess.run(["git", "symbolic-ref", "--short", "HEAD"], cwd=self.repo, capture_output=True,
                                     text=True).stdout.strip()

    def p(self, name):
        return os.path.join(self.repo, "p", name)

    def table(self, rows=ROWS, loops=(), record=True, locate=LOCATE, inputs=None):
        head = ["name\tdemo"] + (["record\tgit:demo-run"] if record else []) + ([f"locate\t{locate}"] if locate else [])
        head += [f"inputs\t{inputs}"] if inputs else []
        body = [f"loop\t{a}\t{b}\t{c}" for a, b, c in loops] + [f"{n}\t{r[0]}\t{r[1]}\t{r[2]}" for n, r in enumerate(rows, 1)]
        write(self.p("parts.tsv"), "".join(l + "\n" for l in head + body))

    def raw_table(self, text):
        write(self.p("parts.tsv"), text)

    def st(self, *args):
        r = subprocess.run([sys.executable, SCRIPT, "p/parts.tsv", *args], cwd=self.repo, capture_output=True, text=True)
        return r.returncode, r.stdout.strip()

    def touch(self, *names):
        for n in names:
            write(os.path.join(self.repo, "out", n), "x\n")

    def head(self, name="demo", args="", phase=None):
        h = hashlib.sha256(" ".join(args.split()).encode()).hexdigest()[:12]
        return f"run 2026-01-01T00:00:00Z /{name} branch={self.branch} args={h}" + (f" phase={phase}" if phase else "")

    def record(self, *lines, head=None):
        write(self.rec, "".join(l + "\n" for l in (head or self.head(),) + lines))

    def lines(self):
        with open(self.rec, encoding="utf8") as f:
            return f.read().splitlines()

    def part(self, n, *refs, phase=None):
        head = f"part {n}" + (f" phase {phase}" if phase else "")
        return f"{head}: " + " + ".join([self.p(f"0{n}.md")] + [self.p(r) for r in refs])


class TestQuery(Base):
    def test_s1_start_writes_record_part_1(self):
        self.table()
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        lines = self.lines()
        self.assertEqual(len(lines), 1, lines)
        self.assertRegex(lines[0], rf"^run \d{{4}}-\d\d-\d\dT\d\d:\d\d:\d\dZ /demo branch={self.branch} args=[0-9a-f]{{12}}$")

    def test_s2_query_without_record_stops(self):
        self.table()
        code, out = self.st()
        self.assertEqual(code, 2)
        self.assertTrue(out.startswith("STOP: no run record"), out)

    def test_s3_first_failing_row(self):
        rows = list(ROWS)
        rows[1] = ("02.md", "r.md", "true")
        self.table(rows)
        self.record("part 1 done", "part 2 done")
        self.touch("a")
        self.assertEqual(self.st(), (0, self.part(3)))

    def test_s4_record_line_without_artifact(self):
        self.table()
        self.record("part 1 done")
        self.assertEqual(self.st(), (0, self.part(1)))

    def test_s5_check_error_stops(self):
        rows = list(ROWS)
        rows[0] = ("01.md", "-", "grep -q x /nonexistent")
        self.table(rows)
        self.record("part 1 done")
        code, out = self.st()
        self.assertEqual(code, 2)
        self.assertTrue(out.startswith("STOP: part 1 check exited 2"), out)

    def test_s9_complete_once(self):
        self.table()
        self.record(*[f"part {i} done" for i in range(1, 6)])
        self.touch("a", "b", "c", "d", "e")
        self.assertEqual(self.st(), (0, "complete"))
        self.assertEqual(self.lines()[-1], "complete")
        rows = list(ROWS)
        rows[0] = ("01.md", "-", "false")
        self.table(rows)
        self.assertEqual(self.st(), (0, "complete"))
        self.assertEqual(self.lines().count("complete"), 1)

    def test_s10_stale_kept_by_query_dropped_by_done(self):
        self.table()
        self.record("part 1 done", "part 3 done", "part 4 done")
        self.touch("a", "c")
        before = self.lines()
        code, out = self.st()
        self.assertEqual(code, 2, out)
        self.assertIn("part 2", out)
        self.assertEqual(self.lines(), before)
        self.touch("b")
        self.assertEqual(self.st("--done", "2"), (0, self.part(4)))
        lines = self.lines()
        self.assertIn("part 3 done", lines)
        self.assertNotIn("part 4 done", lines)


class TestDone(Base):
    def test_s6_done_advances(self):
        self.table()
        self.touch("a")
        self.st("--start")
        self.assertEqual(self.st("--done", "1"), (0, self.part(2, "r.md")))
        self.assertEqual(self.lines()[-1], "part 1 done")

    def test_s7_done_failing_check_writes_nothing(self):
        self.table()
        self.st("--start")
        before = self.lines()
        code, out = self.st("--done", "1")
        self.assertEqual(code, 2)
        self.assertIn("check still fails", out)
        self.assertEqual(self.lines(), before)

    def test_s8_done_wrong_and_retry(self):
        self.table()
        self.touch("a")
        self.st("--start")
        self.st("--done", "1")
        code, out = self.st("--done", "3")
        self.assertEqual(code, 2)
        self.assertIn("part 2 is current", out)
        self.assertEqual(self.st("--done", "1"), (0, self.part(2, "r.md")))

    def test_s11_loop(self):
        rows = list(ROWS)
        rows[2] = ("03.md", "-", 'test -f "$D/c$PHASE"')
        rows[3] = ("04.md", "-", 'test -f "$D/d$PHASE"')
        self.table(rows, loops=[(3, 4, "echo 1 2")])
        self.touch("a", "b")
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        self.assertEqual(self.st("--done", "1"), (0, self.part(2, "r.md")))
        self.assertEqual(self.st("--done", "2"), (0, self.part(3, phase="1")))
        steps = [("c1", "3", self.part(4, phase="1")), ("d1", "4", self.part(3, phase="2")),
                 ("c2", "3", self.part(4, phase="2")), ("d2", "4", self.part(5)), ("e", "5", "complete")]
        for art, n, want in steps:
            self.touch(art)
            self.assertEqual(self.st("--done", n), (0, want), art)
        self.assertEqual(self.lines()[1:], ["part 1 done", "part 2 done", "part 3 done phase 1", "part 4 done phase 1",
                                            "part 3 done phase 2", "part 4 done phase 2", "part 5 done", "complete"])

    def test_s12_phase_pin(self):
        rows = list(ROWS)
        rows[2] = ("03.md", "-", 'test -f "$D/c$PHASE"')
        rows[3] = ("04.md", "-", 'test -f "$D/d$PHASE"')
        self.table(rows, loops=[(3, 4, "echo 1 2")])
        self.touch("a", "b")
        self.assertEqual(self.st("--start", "--phase", "2"), (0, self.part(1)))
        self.st("--done", "1", "--phase", "2")
        self.assertEqual(self.st("--done", "2", "--phase", "2"), (0, self.part(3, phase="2")))
        self.record("part 1 done", "part 2 done", head=self.head(phase="9"))
        code, out = self.st("--phase", "9")
        self.assertEqual(code, 2)
        self.assertIn("not a phase", out)
        self.table()
        code, out = self.st("--phase", "1")
        self.assertEqual(code, 2)
        self.assertIn("no loop", out)

    def test_s16_no_record_table(self):
        self.table(record=False)
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        self.assertFalse(os.path.exists(self.rec))
        self.touch("a")
        self.assertEqual(self.st("--done", "1"), (0, self.part(2, "r.md")))


class TestTable(Base):
    def test_s13_locate_lazy(self):
        self.table(locate="exit 1")
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        self.record("part 1 done")
        code, out = self.st()
        self.assertEqual(code, 2)
        self.assertIn("locate exited 1", out)
        self.table(locate="echo D=out")
        self.touch("a")
        self.assertEqual(self.st(), (0, self.part(2, "r.md")))

    def test_s14_section(self):
        self.table()
        self.assertEqual(self.st("--section", "### Step 4 — X"), (0, "section: " + self.p("04.md")))
        self.assertEqual(self.st("--section", "### Step 4"), (0, "section: " + self.p("04.md")))
        code, out = self.st("--section", "### Step 9")
        self.assertEqual(code, 2)
        self.assertIn("found in 0 files", out)
        write(self.p("05.md"), "### Step 4 — X\n")
        code, out = self.st("--section", "### Step 4 — X")
        self.assertEqual(code, 2)
        self.assertIn("in 2 files", out)

    def test_s15_table_errors(self):
        row = "01.md\t-\ttrue\n"
        cases = [("record\tgit:demo-run\n1\t" + row, "no name line"),
                 ("name\tdemo\n2\t" + row, "numbered 1..m"),
                 ("name\tdemo\n1\t01.md\ttrue\n", "parts.tsv:2"),
                 ("name\tdemo\nloop\t2\t3\tx\nloop\t3\t4\tx\n" + "".join(f"{i}\t" + row for i in range(1, 5)), "overlapping"),
                 ("name\tdemo\nloop\t4\t9\tx\n" + "".join(f"{i}\t" + row for i in range(1, 5)), "outside the rows"),
                 ("name\tdemo\nrecord\tx/.run\n1\t" + row, "record must be git:"),
                 ("name\tdemo\n", "no part rows"),
                 ("name\tdemo\n1\tmissing.md\t-\ttrue\n", "missing.md"),
                 ("name\tdemo\n1\t01.md\tgone.md\ttrue\n", "gone.md")]
        for text, want in cases:
            self.raw_table(text)
            code, out = self.st()
            self.assertEqual(code, 2, text)
            self.assertTrue(out.startswith("STOP: table "), out)
            self.assertIn(want, out)

    def test_s17_timeout(self):
        mod = load_module()
        setattr(mod, "BUDGET_S", 1)
        rows = list(ROWS)
        rows[0] = ("01.md", "-", "sleep 3")
        self.table(rows, record=False)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = mod.main([self.p("parts.tsv")])
        self.assertEqual(code, 2)
        self.assertIn("time budget", buf.getvalue())

    def test_s18_shipped_copies_equal(self):
        mod = load_module()
        self.assertTrue(callable(mod.parse_table))
        for word in ("name", "record", "locate", "loop"):
            self.assertIn(word, mod.TABLE_FORMAT)


def pid_gone(pid):
    try:
        with open(f"/proc/{pid}/stat", encoding="utf8") as f:
            return f.read().split(") ")[1].startswith("Z")
    except OSError:
        return True


class TestStress(Base):
    """The 2026-11-25 stress-test defects (04-opus-split-skill-v2-stress.md), one test per defect."""

    def test_d1_query_never_drops_progress(self):
        self.table()
        self.touch("a", "b")
        self.st("--start")
        self.st("--done", "1")
        self.assertEqual(self.st("--done", "2"), (0, self.part(3)))
        before = self.lines()
        os.rename(os.path.join(self.repo, "out", "a"), os.path.join(self.repo, "out", "a.bak"))
        code, out = self.st()
        self.assertEqual(code, 2, out)
        self.assertRegex(out, r"^STOP: part 1 .*no longer holds.*part 2")
        self.assertEqual(self.lines(), before)
        os.rename(os.path.join(self.repo, "out", "a.bak"), os.path.join(self.repo, "out", "a"))
        self.assertEqual(self.st(), (0, self.part(3)))

    def loop_table(self):
        rows = list(ROWS)
        rows[2] = ("03.md", "-", 'test -f "$D/c$PHASE"')
        rows[3] = ("04.md", "-", 'test -f "$D/d$PHASE"')
        self.table(rows, loops=[(3, 4, "echo 1 2")])
        self.touch("a", "b")

    def test_d2_phase_pin_kept_in_record(self):
        self.loop_table()
        self.st("--start", "--phase", "2")
        self.assertTrue(self.lines()[0].endswith(" phase=2"), self.lines())
        self.st("--done", "1")
        self.assertEqual(self.st("--done", "2"), (0, self.part(3, phase="2")))
        self.assertEqual(self.st(), (0, self.part(3, phase="2")))
        before = self.lines()
        code, out = self.st("--phase", "1")
        self.assertEqual(code, 2, out)
        self.assertIn("pinned to phase 2", out)
        self.assertEqual(self.lines(), before)

    def test_d5_record_identity(self):
        self.table()
        self.touch("a")
        cases = [((self.head(name="other"), "part 1 done"), "/other"), (("complete",), "no run header"),
                 (("",), "no run header"), (("junk",), "no run header")]
        for lines, want in cases:
            write(self.rec, "".join(l + "\n" for l in lines))
            code, out = self.st()
            self.assertEqual(code, 2, (lines, out))
            self.assertIn(want, out)
        self.st("--start")
        self.st("--done", "1")
        subprocess.run(["git", "symbolic-ref", "HEAD", "refs/heads/feat-b"], cwd=self.repo, check=True)
        code, out = self.st()
        self.assertEqual(code, 2, out)
        self.assertIn(f"branch {self.branch}", out)
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        self.assertIn("branch=feat-b", self.lines()[0])

    def test_owner_resume_on_retype(self):
        self.table()
        self.touch("a")
        self.assertEqual(self.st("--start", "--args", "sec  x"), (0, self.part(1)))
        self.st("--done", "1")
        self.assertEqual(self.st("--start", "--args", "sec x"), (0, self.part(2, "r.md")))
        self.assertIn("part 1 done", self.lines())
        self.assertEqual(self.st("--restart", "--args", "sec x"), (0, self.part(1)))
        self.assertEqual(len(self.lines()), 1)
        self.st("--done", "1")
        code, out = self.st("--start", "--args", "other")
        self.assertEqual(code, 2, out)
        self.assertIn("--resume", out)
        self.assertEqual(self.lines()[1:], ["part 1 done"])
        self.record(*[f"part {i} done" for i in range(1, 6)], "complete")
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        self.assertEqual(len(self.lines()), 1)

    def test_args_starting_with_dash(self):
        self.table()
        self.assertEqual(self.st("--start", "--args=--fix the plan"), (0, self.part(1)))
        self.assertEqual(self.st("--restart", "--args="), (0, self.part(1)))

    def test_d6_loop_with_no_phase_stops(self):
        rows = list(ROWS)
        self.table(rows, loops=[(3, 4, "true")])
        self.touch("a", "b")
        self.st("--start")
        self.st("--done", "1")
        code, out = self.st("--done", "2")
        self.assertEqual(code, 2, out)
        self.assertIn("printed no phase", out)

    def test_d7_one_budget_and_group_kill(self):
        mod = load_module()
        self.assertLessEqual(mod.BUDGET_S, 60)
        setattr(mod, "BUDGET_S", 1)
        pidfile = os.path.join(self.repo, "pid")
        rows = list(ROWS)
        rows[0] = ("01.md", "-", "sleep 0.6")
        rows[1] = ("02.md", "-", "sleep 0.6")
        self.table(rows, record=False, locate=None)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(mod.main([self.p("parts.tsv")]), 2)
        self.assertIn("time budget", buf.getvalue())
        rows[0] = ("01.md", "-", f"sleep 30 & echo $! > {pidfile}; wait")
        self.table(rows, record=False, locate=None)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(mod.main([self.p("parts.tsv")]), 2)
        with open(pidfile, encoding="utf8") as f:
            pid = int(f.read())
        deadline = time.monotonic() + 3
        while not pid_gone(pid) and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(pid_gone(pid), f"orphan {pid}")

    def test_d8_section_matching(self):
        write(self.p("01.md"), "# P1\n\n### Step 1 — Setup\n\nx\n")
        write(self.p("02.md"), "# P2\n\n### Step 10 — Report\n\nStep 1\n")
        write(self.p("03.md"), "# P3\n\n5. **Generate checklist** - Create it:\n   1. **Sub** item\n")
        write(self.p("04.md"), "# P4\n\n```\n### Step 1 — Setup\n```\n")
        write(self.p("05.md"), "# P5\n")  # a `### Step 5` heading would win over the `5. **x**` label
        self.table()
        for q, f in (("### Step 1", "01.md"), ("Step 1", "01.md"), ("Step 10", "02.md"), ("## Step 10 — Report", "02.md"),
                     ("5. **Generate checklist**", "03.md"), ("Step 5", "03.md"), ("Generate checklist", "03.md")):
            refs = " + " + self.p("r.md") if f == "02.md" else ""
            self.assertEqual(self.st("--section", q), (0, "section: " + self.p(f) + refs), q)
        code, out = self.st("--section", "## User Input")
        self.assertEqual(code, 2, out)
        self.assertIn("no part or ref has it as a heading or step label", out)
        self.assertNotIn("a router section is in context already", out)

    def test_d9_every_answer_is_one_line(self):
        self.table()
        with open(self.rec, "wb") as f:
            f.write(b"\xff\xfe\x00junk\n")
        code, out = self.st()
        self.assertEqual((code, len(out.splitlines())), (2, 1), out)
        self.assertTrue(out.startswith("STOP: "), out)
        rows = list(ROWS)
        for check in ("printf '\\xff\\xfe'; exit 2", "python3 -c \"import sys; sys.stderr.write('E' * 50000); sys.exit(2)\""):
            rows[0] = ("01.md", "-", check)
            self.table(rows, record=False)
            code, out = self.st()
            self.assertEqual((code, len(out.splitlines())), (2, 1), out[:400])
            self.assertLessEqual(len(out), 300)
        r = subprocess.run([sys.executable, SCRIPT, "p/parts.tsv", "--done", "abc"], cwd=self.repo, capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stderr, "")
        self.assertTrue(r.stdout.startswith("STOP: ") and len(r.stdout.splitlines()) == 1, r.stdout)

    def test_d10_locate_without_variables_stops(self):
        for locate in ("echo Something went wrong", "echo {}", "echo [1,2]"):
            self.table(locate=locate)
            self.record("part 1 done")
            code, out = self.st()
            self.assertEqual(code, 2, (locate, out))
            self.assertIn("locate printed no variables", out)

    def test_d15_done_in_a_loop_names_its_phase(self):
        self.loop_table()
        self.st("--start")
        self.st("--done", "1")
        self.st("--done", "2")
        self.touch("c1", "d1")
        self.st("--done", "3", "--in", "1")
        self.assertEqual(self.st("--done", "4", "--in", "1"), (0, self.part(3, phase="2")))
        self.assertEqual(self.st("--done", "4", "--in", "1"), (0, self.part(3, phase="2")))
        self.touch("c2")
        before = self.lines()
        self.assertEqual(self.st("--done", "3", "--in", "1"), (0, self.part(3, phase="2")))
        code, out = self.st("--done", "3", "--in", "9")
        self.assertEqual(code, 2, out)
        self.assertIn("part 3 phase 2 is current", out)
        self.assertEqual(self.lines(), before)
        self.assertEqual(self.st("--done", "3", "--in", "2"), (0, self.part(4, phase="2")))

    def test_d18_done_without_record_checks_the_part(self):
        self.table(record=False)
        code, out = self.st("--done", "3")
        self.assertEqual(code, 2, out)
        self.assertIn("part 1 is current", out)
        self.touch("a")
        self.assertEqual(self.st("--done", "1"), (0, self.part(2, "r.md")))
        self.assertEqual(self.st("--done", "1"), (0, self.part(2, "r.md")))


# The /dpf.plan pilot split (dp-forge docs/tmp/split-dpf.plan-20261125-1847): every heading, top-level `N. **x**`
# label and fence line of each part and ref, in original order; bodies dropped.
PILOT = {
    "01.md": "### Step 1 — Prerequisites\n```\n```\n### Step 1.5 — Snapshot staleness gate (deterministic, read-only)\n"
             "### Step 1.6 — Module Registry validate gate (deterministic, read-only) — ADR-023 Phase 2\n"
             "### Step 2 — Constraint table parse + tag extraction\n### Step 2c — Spec-audit gate (cached, 24h freshness)\n"
             "### Step 3 — Reuse short-circuit\n### Step 4 — Research dispatch (conditional)\n"
             "### Step 4.5 — Design-approach decision gate (load-bearing rows)\n3. **Regeneration guard**: x\n",
    "02.md": "### Step 5 — Module Placement Map (mandatory)\n```markdown\n## Module Placement Map\n```\n"
             "7. **Reuse Plan (mandatory when a row carries a reuse signal)**: x\n9. **Registry/variant completeness**: x\n"
             "10. **Sweep rows** (cross-cutting mechanical change): x\n```\n```\n### Step 6 — Conditional design artifacts\n"
             "### Step 6b — Layout PASS-2 enrichment\n",
    "03.md": "### Step 7 — API Contracts per Batch (REQUIRED unless all rows are `{S}`)\n```markdown\n"
             "### Surface: src/features/<feature>/components/<Surface>.tsx\n```\n"
             "### Step 7.5 — Plan gate (deterministic, MANDATORY)\n### Step 7.6 — Reality-Probe (loud-skip)\n",
    "04.md": "### Step 8 — Cross-feature responsibility audit (loud-skip)\n"
             "### Step 8b — Architecture & data-flow audit (loud-skip)\n1. **Route to `architectural-reviewer` FIRST** x\n"
             "2. **Tier-mutation direction**: x\n3. **Page-vs-panel**: x\n4. **Reuse-via-composition**: x\n"
             "5. **Tier-writer table** — x\n6. **Direction-check table** — x\n7. **Persisted-state migration note** — x\n"
             "### Step 9 — Concurrent mutation audit (loud-skip)\n### Step 10 — Quickstart + agent context\n"
             "1. **`quickstart.json`** x\n   ```bash\n   ```\n2. **Agent context update** — x\n",
    "05.md": "### Step 10b — Decision ledger (MANDATORY)\n### Step 11 — Re-evaluate Constitution Check post-design\n"
             "### Step 12 — Report\n### Step 13 — Plan audit dispatch + artifact (MANDATORY, loud-skip)\n"
             "3. **Resolve, then re-check once.** x\n4. **Re-dispatch on every plan regeneration.** x\n",
    "ref-common.md": "**Artifact model.** x\n\n---\n\n## Guidelines\n",
    "ref-scope.md": "From ### Step 4.5 — Design-approach decision gate (load-bearing rows):\n",
    "ref-plan-skeleton.md": "```json\n{}\n```\n",
    "ref-consumer-closure.md": "8. **Consumer closure** (type/contract changes): x\n",
}
PILOT_REFS = [("ref-common.md", "ref-scope.md", "ref-plan-skeleton.md"),
              ("ref-common.md", "ref-consumer-closure.md", "ref-plan-skeleton.md"),
              ("ref-common.md", "ref-consumer-closure.md"), ("ref-common.md", "ref-scope.md", "ref-consumer-closure.md"),
              ("ref-common.md", "ref-scope.md")]


class TestFixLoop05(Base):
    """Phase-05 review of the /dpf.plan pilot (05-review-opus.md): record identity, freshness, section STOP text."""

    def stamp(self):
        return calendar.timegm(time.strptime(self.lines()[0].split()[1], "%Y-%m-%dT%H:%M:%SZ"))

    def test_f1_record_mtime_is_the_run_start(self):
        rows = list(ROWS)
        rows[0] = ("01.md", "-", 'test -s "$D/a" && test "$D/a" -nt "$RECORD"')
        self.table(rows)
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        start = self.stamp()
        self.assertEqual(os.path.getmtime(self.rec), start)
        self.touch("a")
        a = os.path.join(self.repo, "out", "a")
        os.utime(a, (start - 60, start - 60))  # an earlier run's file
        code, out = self.st("--done", "1")
        self.assertEqual(code, 2, out)
        self.assertIn("check still fails", out)
        os.utime(a, (start + 1, start + 1))  # written in this run
        self.assertEqual(self.st("--done", "1"), (0, self.part(2, "r.md")))
        self.assertEqual(os.path.getmtime(self.rec), start)
        self.record("part 1 done")  # a hand-seeded record: its mtime is now, its header says 2026-01-01
        self.assertEqual(self.st(), (0, self.part(2, "r.md")))
        self.assertEqual(os.path.getmtime(self.rec), self.stamp())

    def test_f6_inputs_identify_the_run(self):
        write(os.path.join(self.repo, "in.txt"), "v1\n")
        self.table(inputs="cat in.txt")
        self.touch("a")
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        self.assertIn(" inputs=" + hashlib.sha256(b"v1\n").hexdigest()[:12], self.lines()[0])
        self.st("--done", "1")
        self.assertEqual(self.st("--start"), (0, self.part(2, "r.md")))
        self.assertIn("part 1 done", self.lines())
        write(os.path.join(self.repo, "in.txt"), "v2\n")
        code, out = self.st("--start")
        self.assertEqual(code, 2, out)
        self.assertIn("other inputs", out)
        self.assertEqual(self.st("--restart"), (0, self.part(1)))
        self.assertEqual(len(self.lines()), 1)
        self.table(inputs='echo "$D"')
        self.assertEqual(self.st("--restart"), (0, self.part(1)))
        self.assertIn(" inputs=" + hashlib.sha256(b"out\n").hexdigest()[:12], self.lines()[0])
        self.table(inputs="exit 3")
        code, out = self.st("--start")
        self.assertEqual(code, 2, out)
        self.assertIn("inputs command exited 3", out)


class TestSection(Base):
    def pilot(self):
        for name, text in PILOT.items():
            write(self.p(name), text)
        self.table(rows=[(f"0{n}.md", ",".join(r), "true") for n, r in enumerate(PILOT_REFS, 1)], record=False)

    def line(self, n):
        return "section: " + " + ".join(self.p(f) for f in (f"0{n}.md",) + PILOT_REFS[n - 1])

    def test_qa5_pilot_measured_cases(self):
        """Measured at e3fa271: Step 5 → part 4, Step 8 → ref-consumer-closure, Step 7 and Step 3 → STOP, no refs."""
        self.pilot()
        for q, n in (("Step 5", 2), ("Step 8", 4), ("Step 7", 3), ("Step 3", 1)):
            self.assertEqual(self.st("--section", q), (0, self.line(n)), q)

    def test_qa5_heading_beats_list_label_and_no_prefix_across_dot(self):
        self.pilot()
        for q, n in (("Step 1", 1), ("Step 10", 4), ("Step 10b", 5), ("Step 4", 1), ("Step 4.5", 1), ("Step 7.5", 3),
                     ("Step 6", 2), ("### Step 7 — API Contracts per Batch (REQUIRED unless all rows are `{S}`)", 3),
                     ("Step 7 — API Contracts per Batch (REQUIRED unless all rows are `{S}`)", 3),
                     ("## Step 13 — Plan audit dispatch + artifact (MANDATORY, loud-skip)", 5),
                     ("Tier-writer table", 4), ("Step 2c", 1)):
            self.assertEqual(self.st("--section", q), (0, self.line(n)), q)
        self.assertEqual(self.st("--section", "Consumer closure"), (0, "section: " + self.p("ref-consumer-closure.md")))

    def test_qa5_fenced_headings_ignored(self):
        self.pilot()
        code, out = self.st("--section", "Module Placement Map")
        self.assertEqual(code, 2, out)
        self.assertIn("found in 0 files", out)
        write(self.p("01.md"), PILOT["01.md"] + "````markdown\n```\n### Step 11 — fenced\n```\n````\n")
        self.assertEqual(self.st("--section", "Step 11"), (0, self.line(5)))
        write(self.p("01.md"), PILOT["01.md"] + "~~~\n```\n### Step 11 — fenced\n~~~\n")
        self.assertEqual(self.st("--section", "Step 11"), (0, self.line(5)))
        write(self.p("01.md"), PILOT["01.md"] + "```\n### Step 11 — fenced\n```\n### Step 11 — not fenced\n")
        code, out = self.st("--section", "Step 11")
        self.assertEqual(code, 2, out)
        self.assertIn("in 2 files", out)


class TestReviewW209(Base):
    """W2-09 review of the /dpf.plan merge: a retype with other args or inputs STOPs (F1); I/O errors STOP (F7)."""

    def open_run(self):
        write(os.path.join(self.repo, "in.txt"), "v1\n")
        self.table(inputs="cat in.txt")
        self.touch("a")
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        self.assertEqual(self.st("--done", "1"), (0, self.part(2, "r.md")))
        return self.lines()

    def test_f1_retype_with_other_args_or_inputs_stops(self):
        before = self.open_run()
        code, out = self.st("--start", "--args", "continue")
        self.assertEqual(code, 2, out)
        for needle in ("an unfinished run of /demo", "last: part 1 done", "other args —", "--restart", "--resume",
                       "in place of --start"):
            self.assertIn(needle, out)
        self.assertEqual(self.lines(), before)  # nothing written
        write(os.path.join(self.repo, "in.txt"), "v2\n")  # a part rewrote one of its inputs
        code, out = self.st("--start")
        self.assertEqual(code, 2, out)
        self.assertIn("other inputs —", out)
        code, out = self.st("--start", "--args", "continue")
        self.assertIn("other args and inputs —", out)
        self.assertEqual(self.lines(), before)
        self.assertLessEqual(len(out), 300)  # LINE_MAX, the "STOP: " prefix included

    def test_f1_resume_adopts_new_header_keeps_start_and_parts(self):
        before = self.open_run()
        write(os.path.join(self.repo, "in.txt"), "v2\n")
        self.assertEqual(self.st("--resume", "--args", "go on"), (0, self.part(2, "r.md")))
        head = self.lines()[0]
        self.assertEqual(head.split()[1], before[0].split()[1])  # the run's start stamp stays
        self.assertIn(" args=" + hashlib.sha256(b"go on").hexdigest()[:12], head)
        self.assertIn(" inputs=" + hashlib.sha256(b"v2\n").hexdigest()[:12], head)
        self.assertEqual(self.lines()[1:], ["part 1 done"])
        self.assertEqual(os.path.getmtime(self.rec),
                         calendar.timegm(time.strptime(head.split()[1], "%Y-%m-%dT%H:%M:%SZ")))
        self.assertEqual(self.st("--start", "--args", "go on"), (0, self.part(2, "r.md")))  # now the same run
        self.assertEqual(self.st("--resume", "--args", "go on"), (0, self.part(2, "r.md")))  # idempotent
        self.assertEqual(self.st("--restart"), (0, self.part(1)))
        self.assertEqual(len(self.lines()), 1)

    def test_f1_resume_without_an_open_run_stops(self):
        self.table()
        code, out = self.st("--resume")
        self.assertEqual(code, 2, out)
        self.assertIn("no unfinished run of /demo", out)
        self.assertFalse(os.path.exists(self.rec))
        for head, tail in ((self.head(), ("complete",)), (self.head(name="other"), ()),
                           (self.head().replace(f"branch={self.branch}", "branch=feat-x"), ())):
            self.record(*tail, head=head)
            before = self.lines()
            code, out = self.st("--resume")
            self.assertEqual(code, 2, (head, out))
            self.assertIn("no unfinished run of /demo", out)
            self.assertEqual(self.lines(), before)
        code, out = self.st("--resume", "--start")
        self.assertEqual(code, 2, out)
        self.assertIn("usage:", out)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root ignores file modes")
    def test_f7_io_error_is_a_stop(self):
        self.table()
        git_dir = os.path.join(self.repo, ".git")
        os.chmod(git_dir, 0o555)
        self.addCleanup(os.chmod, git_dir, 0o755)
        r = subprocess.run([sys.executable, SCRIPT, "p/parts.tsv", "--start"], cwd=self.repo, capture_output=True,
                           text=True)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertTrue(r.stdout.startswith("STOP: "), r.stdout)
        self.assertIn("Permission denied", r.stdout)
        self.assertEqual(r.stderr, "")


class TestMdCheckW208(Base):
    """W2-08 md check (dp-forge F-991): an empty --section STOPs; it never falls through to the full-run query."""

    def test_f991_empty_section_stops(self):
        self.table()
        self.touch("a")
        self.assertEqual(self.st("--start"), (0, self.part(1)))
        before = self.lines()
        for q in ("", "   ", "###", "## "):
            code, out = self.st("--section", q)
            self.assertEqual(code, 2, (q, out))
            self.assertEqual(out, "STOP: --section given an empty heading: name the heading to run", q)
        self.assertEqual(self.lines(), before)  # nothing written


if __name__ == "__main__":
    unittest.main()
