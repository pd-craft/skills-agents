#!/usr/bin/env python3
"""check-split.py — the deterministic half of the dp-split-skill skill.

init · state · refs · build · verify · trace. Python 3 stdlib only.
Exit codes: 0 done/pass (warnings allowed) · 3 findings (verify FAIL, failed trace) · 2 usage or infrastructure error.
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

SCHEMA = r"""coverage.json schema (version 1):

{
  "schema": 1,
  "root": "<absolute dir: the worktree or checkout root>",
  "layout": {
    "router": "<root-relative router path = the target's path in root>",
    "parts_dir": "<root-relative dir>",
    "refs_dir": "<root-relative dir or null>",
    "pointer_prefixes": [{"prefix": "<text a pointer starts with>", "base": "<root-relative dir it stands for>"}]
  },
  "frontmatter_add": ["name: <x>"],
  "blocks": [{"id": "<unique>", "start": 1, "end": 1, "note": "<optional>"}],
  "files": [{"path": "<root-relative>", "role": "router|part|ref",
             "items": [{"block": "<id>"}, {"block": "<id>", "dup": true}, {"glue": "<workdir-relative glue file>"}]}],
  "incoming": [{"from": "<file:line>", "kind": "heading|path", "target": "<root-relative>", "heading": "<exact line, kind heading only>"}],
  "allow": {"router_max_chars": 8000, "router_warn_chars": 6000, "read_budget_bytes": 15000, "part_warn_bytes": 12000}
}

- There is exactly one `router` file, and its path equals `layout.router`.
- `blocks` use the line numbers of `00-original.md` and must not include frontmatter lines.
- `allow` and `incoming` are optional (`allow` falls back to the defaults, `incoming` to `[]`), and `frontmatter_add` defaults to `[]`.
"""

ALLOW = {"router_max_chars": 8000, "router_warn_chars": 6000, "read_budget_bytes": 15000, "part_warn_bytes": 12000}
ORIG = "00-original.md"
HEAD = re.compile(r"^(#{1,4}) (.+)$")
SUBST = [r"\$ARGUMENTS\b", r"\$ARGUMENTS\[\d+\]", r"\$\d+(?!\w)", r"\$\{CLAUDE_[A-Z_]+\}", r"!`", r"```!"]
IMPORT = re.compile(r"^\s*@[\w./~-]+\.md\b")
FILE_REL = [re.compile(r"([\w.-]+\.(?:md|sh|py|json)) \(this dir\)"), re.compile(r"\]\((\.{1,2}/[^)]+)\)"),
            re.compile(r"`(\.{1,2}/[^`]+)`")]
REL_WORD = re.compile(r"\b(below|above|the following|as follows|this step|previous step|next step)\b", re.I)
WORD_FIRST = {"above", "previous step"}
WORD_LAST = {"below", "the following", "as follows", "next step"}
BUILT = "03-built.txt"
ROUTER_SUM = "03-router.sha256"
TRUNC_MARK = "[... skill content truncated for compaction"
SKIP_DIRS = {".git", "node_modules", "worktrees", "logs", "log", "project-snapshot", "dist", "coverage"}
SKIP_REL = {"docs/tmp", "notes/tmp"}
MAX_FILE = 2 * 1024 * 1024
REF_ORDER = ["label", "path", "dirglob", "invocation", "basename", "heading"]
LABEL = re.compile(r"^(.*?\d[\w.]*)\s*(?: [—–-] |: )")
REFS_MAX = 200000
PHASE_FILES = {"01": "01-inventory.md", "02": "02-design.md", "03": "03-build.md", "04": "04-verify.md",
               "05": "05-review.md", "06": "06-prove.md"}
Ctx = collections.namedtuple("Ctx", "wd cov orig fm_end blocks glue measure")


class CSError(Exception):
    """A usage or infrastructure error: exit 2."""


def need(cond, msg):
    if not cond:
        raise CSError(msg)


# ---------- small I/O helpers ----------

def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def write_bytes(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def write_json(path, obj):
    write_bytes(path, (json.dumps(obj, indent=2, ensure_ascii=False) + "\n").encode())


def load_json(path):
    try:
        with open(path, encoding="utf8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise CSError(f"{path}: {e}") from e


def dec(b):
    return b.decode("utf8", "replace")


def lines_of(data):
    """Split bytes on \\n only, keeping line ends (line numbers match grep -n)."""
    parts = data.split(b"\n")
    return [p + b"\n" for p in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def text_lines(data):
    return [dec(l).rstrip("\r\n") for l in lines_of(data)]


def norm(s):
    """Copied from dp-fan-out-subagents/scripts/doc_check.py."""
    s = re.sub(r"\s+", " ", s.strip())
    return re.sub(r" ?\| ?", "|", s) if s.startswith("|") else s


def status(path):
    try:
        with open(path, encoding="utf8") as f:
            first = f.readline().strip()
    except OSError:
        return "missing"
    return first[len("STATUS: "):].strip() if first.startswith("STATUS: ") else first


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git_toplevel(cwd):
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True)
    except OSError:
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def main_worktree(cwd):
    """The main worktree's root, so a cwd inside a linked worktree finds the same work dirs."""
    try:
        r = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=cwd,
                           capture_output=True, text=True)
    except OSError:
        return None
    common = r.stdout.strip()
    return os.path.dirname(common) if r.returncode == 0 and os.path.basename(common) == ".git" else None


def repo_dir(opt):
    if opt:
        return os.path.realpath(opt)
    cwd = os.getcwd()
    return main_worktree(cwd) or git_toplevel(cwd) or cwd


def target_path(target, repo):
    """A relative target resolves against the main worktree root, never against a cwd inside a worktree."""
    return os.path.normpath(os.path.join(repo, target))


def wd_base(repo):
    notes = os.path.join(repo, "notes", "tmp")
    return notes if os.path.isdir(notes) else os.path.join(repo, "docs", "tmp")


# ---------- target: kind, name, frontmatter ----------

def find_fm_end(lines):
    if not lines or lines[0] != "---":
        return 0
    end = next((n for n, l in enumerate(lines[1:], 2) if l == "---"), None)
    need(end is not None, "frontmatter opened on line 1 has no closing ---")
    return end


def target_kind(given, real):
    if "SKILL.md" in (os.path.basename(given), os.path.basename(real)):
        return "skill"
    for p in (given, real):
        if p.endswith(".md") and "commands" in p.split(os.sep)[:-1]:
            return "command"
    raise CSError("unsupported target: only a SKILL.md or a .md under a commands/ dir")


def command_name(given, real):
    for p in (given, real):
        parts = p.split(os.sep)
        idx = [k for k, c in enumerate(parts[:-1]) if c == "commands"]
        if idx:
            return ":".join(parts[idx[-1] + 1:-1] + [os.path.splitext(parts[-1])[0]])
    raise CSError("unsupported target: only a SKILL.md or a .md under a commands/ dir")


def fm_lines(lines, fm_end):
    return lines[1:max(fm_end - 1, 0)]


def fm_value(lines, fm_end, key):
    for l in fm_lines(lines, fm_end):
        m = re.match(rf"^{key}:\s*(.*)$", l)
        if m:
            return m.group(1).strip().strip("'\"")
    return None


def arg_names(lines, fm_end):
    fm = fm_lines(lines, fm_end)
    for i, l in enumerate(fm):
        m = re.match(r"^arguments:\s*(.*)$", l)
        if m:
            return re.findall(r"[\w-]+", m.group(1)) if m.group(1).strip() else list_items(fm[i + 1:])
    return []


def list_items(rest):
    out = []
    for l in rest:
        m = re.match(r"^\s*-\s+['\"]?([\w-]+)", l)
        if not m:
            break
        out.append(m.group(1))
    return out


def target_name(kind, given, real, lines, fm_end):
    if kind == "command":
        return command_name(given, real)
    return fm_value(lines, fm_end, "name") or os.path.basename(os.path.dirname(real))


# ---------- measure ----------

def entry(n, text, **kw):
    return {"line": n, "text": text[:200], **kw}


def subst_hits(lines, args=()):
    pats = [re.compile(p) for p in SUBST + [rf"\${re.escape(a)}\b" for a in args]]
    return [entry(n, l) for n, l in enumerate(lines, 1) if any(p.search(l) for p in pats)]


def unfenced(lines, start):
    fence = False
    for n, l in enumerate(lines, 1):
        if l.startswith("```") or l.startswith("~~~"):
            fence = not fence
        elif n > start and not fence:
            yield n, l


def sections(lines, fm_end):
    heads = [(n, len(m.group(1)), l) for n, l in unfenced(lines, fm_end) for m in [HEAD.match(l)] if m]
    out = []
    for i, (n, lvl, text) in enumerate(heads):
        end = next((h[0] - 1 for h in heads[i + 1:] if h[1] <= lvl), len(lines))
        chunk = "".join(l + "\n" for l in lines[n - 1:end])
        out.append(entry(n, text, level=lvl, chars=len(chunk), bytes=len(chunk.encode())))
    return out


def file_relative(lines):
    return [entry(n, l, token=m.group(1)) for n, l in enumerate(lines, 1) for rx in FILE_REL for m in rx.finditer(l)]


def measure(data, lines, fm_end):
    body = b"".join(lines_of(data)[fm_end:])
    return {
        "fm_end": fm_end, "lines": len(lines), "body_chars": len(dec(body)), "body_bytes": len(body),
        "sections": sections(lines, fm_end),
        "substitution": subst_hits(lines, arg_names(lines, fm_end)),
        "imports": [entry(n, l) for n, l in enumerate(lines, 1) if IMPORT.match(l)],
        "file_relative": file_relative(lines),
        "relative_wording": [entry(n, l, word=w) for n, l in unfenced(lines, fm_end)
                             for w in dict.fromkeys(m.group(1).lower() for m in REL_WORD.finditer(l))],
    }


# ---------- work dir discovery ----------

def wd_key(path):
    m = re.match(r"^(.*-\d{8}-\d{4})(?:-(\d+))?$", os.path.basename(path))
    return (m.group(1), int(m.group(2) or 1)) if m else (os.path.basename(path), 0)


def candidates(repo, real):
    base = wd_base(repo)
    if not os.path.isdir(base):
        return []
    out = []
    for d in os.listdir(base):
        p = os.path.join(base, d)
        rec = os.path.join(p, "00-target.json")
        if d.startswith("split-") and os.path.isfile(rec) and not os.path.exists(os.path.join(p, "ABANDONED")):
            out += [p] if load_json(rec).get("realpath") == real else []
    return sorted(out, key=wd_key)


def work_dirs(repo, real):
    """The cwd repo's work dirs for the target; none there → those in the target's own repo (init ran there)."""
    own = main_worktree(os.path.dirname(real)) or git_toplevel(os.path.dirname(real))
    return candidates(repo, real) or (candidates(own, real) if own and own != repo else [])


def finished(wd):
    if status(os.path.join(wd, "06-proof.md")) == "done":
        return True
    return status(os.path.join(wd, "01-inventory.md")) == "done" and no_split(wd)


def no_split(wd):
    try:
        text = read_bytes(os.path.join(wd, "01-inventory.md"))
    except OSError:
        return False
    return any(l.startswith("VERDICT: no-split") for l in text_lines(text))


def new_workdir(repo, name):
    base = wd_base(repo)
    if not os.path.isdir(base):
        os.makedirs(base)
        write_bytes(os.path.join(base, ".gitignore"), b"*\n")
    stem = f"split-{name.replace(':', '-')}-{datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%d-%H%M')}"
    path, k = os.path.join(base, stem), 1
    while os.path.exists(path):
        k += 1
        path = os.path.join(base, f"{stem}-{k}")
    os.makedirs(path)
    return path


# ---------- init ----------

def claim(repo, real, new):
    open_dirs = [c for c in work_dirs(repo, real) if not finished(c)]
    need(not open_dirs or new, f"unfinished work dir {open_dirs[-1] if open_dirs else ''} — use --new")
    for d in open_dirs:
        write_bytes(os.path.join(d, "ABANDONED"), (utc_now() + "\n").encode())


def target_record(a, given, real, data, lines):
    fm_end = find_fm_end(lines)
    kind = target_kind(given, real)
    top = git_toplevel(os.path.dirname(real))
    body = b"".join(lines_of(data)[fm_end:])
    return {"schema": 1, "path": given, "realpath": real, "kind": kind,
            "name": target_name(kind, given, real, lines, fm_end), "target_repo": top,
            "rel_path": os.path.relpath(real, top) if top else None, "fm_end": fm_end, "lines": len(lines),
            "body_chars": len(dec(body)), "body_bytes": len(body), "threshold": a.threshold,
            "verdict": "split" if len(dec(body)) >= a.threshold else "no-split", "created": utc_now()}


def cmd_init(a):
    repo = repo_dir(a.repo)
    given = target_path(a.target, repo)
    real = os.path.realpath(given)
    need(os.path.isfile(real), f"not found: {a.target}")
    target_kind(given, real)
    data = read_bytes(real)
    lines = text_lines(data)
    rec = target_record(a, given, real, data, lines)
    claim(repo, real, a.new)
    wd = new_workdir(repo, rec["name"])
    shutil.copyfile(real, os.path.join(wd, ORIG))
    write_json(os.path.join(wd, "00-target.json"), rec)
    write_json(os.path.join(wd, "01-measure.json"), measure(data, lines, rec["fm_end"]))
    print(json.dumps({**rec, "workdir": wd}, indent=2, ensure_ascii=False))
    return 0


# ---------- coverage.json load + compose (shared by build, verify, state) ----------

def check_shape(cov):
    need(isinstance(cov, dict), "coverage.json: not a JSON object")
    for key, typ in (("schema", int), ("root", str), ("layout", dict), ("blocks", list), ("files", list)):
        need(isinstance(cov.get(key), typ), f"coverage.json: '{key}' missing or not {typ.__name__}")
    need(cov["schema"] == 1, "coverage.json: schema must be 1")
    cov.setdefault("frontmatter_add", [])
    cov.setdefault("incoming", [])
    cov["allow"] = {**ALLOW, **cov.get("allow", {})}
    need(all(isinstance(s, str) for s in cov["frontmatter_add"]), "coverage.json: frontmatter_add must be strings")
    check_layout(cov["layout"])
    for b in cov["blocks"]:
        need(isinstance(b, dict) and isinstance(b.get("id"), str) and isinstance(b.get("start"), int)
             and isinstance(b.get("end"), int), f"coverage.json: bad block {b}")
    for f in cov["files"]:
        check_file(f)
    for e in cov["incoming"]:
        need(isinstance(e, dict) and all(isinstance(e.get(k), str) for k in ("from", "kind", "target"))
             and (e["kind"] != "heading" or isinstance(e.get("heading"), str)), f"coverage.json: bad incoming {e}")


def check_layout(lay):
    need(isinstance(lay.get("router"), str) and isinstance(lay.get("parts_dir"), str),
         "coverage.json: layout.router and layout.parts_dir must be strings")
    need(lay.get("refs_dir") is None or isinstance(lay["refs_dir"], str), "coverage.json: layout.refs_dir")
    pp = lay.get("pointer_prefixes")
    need(isinstance(pp, list) and all(isinstance(p, dict) and isinstance(p.get("prefix"), str)
                                      and isinstance(p.get("base"), str) for p in pp),
         "coverage.json: layout.pointer_prefixes must be a list of {prefix, base}")


def check_file(f):
    need(isinstance(f, dict) and isinstance(f.get("path"), str) and f.get("role") in ("router", "part", "ref")
         and isinstance(f.get("items"), list), f"coverage.json: bad files entry {f}")
    for it in f["items"]:
        ok = isinstance(it, dict) and (isinstance(it.get("block"), str) != isinstance(it.get("glue"), str))
        need(ok, f"coverage.json: bad item {it} in {f.get('path')}")


def check_refs(cov, fm_end, n):
    blocks = {}
    for b in cov["blocks"]:
        need(b["start"] <= b["end"], f"coverage.json: block {b['id']} start {b['start']} > end {b['end']}")
        need(fm_end + 1 <= b["start"] and b["end"] <= n,
             f"coverage.json: block {b['id']} {b['start']}–{b['end']} outside the body {fm_end + 1}–{n}")
        blocks.setdefault(b["id"], (b["start"], b["end"]))
    for f in cov["files"]:
        for it in f["items"]:
            need("glue" in it or it["block"] in blocks, f"coverage.json: unknown block {it.get('block')}")
    routers = [f for f in cov["files"] if f["role"] == "router"]
    need(len(routers) == 1 and routers[0]["path"] == cov["layout"]["router"],
         "coverage.json: exactly one router file, its path = layout.router")
    need(fm_end > 0 or not cov["frontmatter_add"], "coverage.json: frontmatter_add needs a frontmatter")
    return blocks


def check_paths(cov):
    """Every file stays under root, also after symlinks resolve: a linked dir (a project's .claude/skills/<name>
    link into a shared checkout) would carry the build into a live checkout."""
    root = os.path.normpath(cov["root"])
    need(os.path.isabs(root), f"coverage.json: root {root} is not absolute")
    need(os.path.realpath(root) == root, f"coverage.json: root {root} is reached through a symlink — give the "
         "real path of a worktree of the target's own repo")
    for f in cov["files"]:
        full = os.path.normpath(os.path.join(root, f["path"]))
        need(not os.path.isabs(f["path"]) and os.path.commonpath([root, full]) == root,
             f"coverage.json: path {f['path']} is absolute or outside root")
        real = os.path.realpath(full)
        need(os.path.commonpath([root, real]) == root, f"coverage.json: {f['path']} resolves outside root through "
             f"a symlink ({real}) — build in a worktree of the target's own repo")


def load_glue(wd, cov):
    glue = {}
    for g in sorted({it["glue"] for f in cov["files"] for it in f["items"] if "glue" in it}):
        p = os.path.join(wd, g)
        need(os.path.isfile(p), f"missing glue file {g}")
        glue[g] = read_bytes(p)
        need(glue[g].endswith(b"\n"), f"glue file {g} does not end with a newline")
    return glue


def load(wd):
    cov = load_json(os.path.join(wd, "coverage.json"))
    try:
        orig = lines_of(read_bytes(os.path.join(wd, ORIG)))
    except OSError as e:
        raise CSError(f"{ORIG}: {e}") from e
    fm_end = find_fm_end(text_lines(b"".join(orig)))
    check_shape(cov)
    blocks = check_refs(cov, fm_end, len(orig))
    check_paths(cov)
    glue = load_glue(wd, cov)
    meas = load_json(os.path.join(wd, "01-measure.json"))
    return Ctx(wd, cov, orig, fm_end, blocks, glue, meas)


def frontmatter(ctx):
    if ctx.fm_end == 0:
        return b""
    add = b"".join(s.encode() + b"\n" for s in ctx.cov["frontmatter_add"])
    return b"".join(ctx.orig[:ctx.fm_end - 1]) + add + ctx.orig[ctx.fm_end - 1]


def item_bytes(ctx, it, more):
    if "glue" in it:
        return ctx.glue[it["glue"]]
    s, e = ctx.blocks[it["block"]]
    data = b"".join(ctx.orig[s - 1:e])
    return data + b"\n" if more and not data.endswith(b"\n") else data


def compose(ctx, f):
    items = f["items"]
    head = [frontmatter(ctx)] if f["role"] == "router" else []
    return b"".join(head + [item_bytes(ctx, it, k + 1 < len(items)) for k, it in enumerate(items)])


def full_path(ctx, rel):
    return os.path.normpath(os.path.join(ctx.cov["root"], rel))


def disk(ctx, f):
    try:
        return read_bytes(full_path(ctx, f["path"]))
    except OSError:
        return None


def size_line(f, data):
    return f"{f['path']} {len(data)} bytes {len(dec(data))} chars {f['role']}"


# ---------- build ----------

def cmd_build(a):
    ctx = load(os.path.abspath(a.workdir))
    st = lambda f: status(os.path.join(ctx.wd, f))  # noqa: E731
    for rule in (r_inventory, r_design):
        hit = rule(st, ctx.wd, None)
        need(hit is None, f"build waits for phases 01–02: {hit[1] if hit else ''} — run state")
    out = [(f, compose(ctx, f)) for f in ctx.cov["files"]]
    done = {os.path.normpath(p) for p in built_log(ctx.wd)}
    clash = [f["path"] for f, _ in out if f["role"] != "router" and os.path.normpath(f["path"]) not in done
             and os.path.lexists(full_path(ctx, f["path"]))]
    need(not clash, f"would overwrite a file no build wrote: {', '.join(clash)} — pick another name (phase 02)")
    log = sorted(done | {os.path.normpath(f["path"]) for f, _ in out})
    write_bytes(os.path.join(ctx.wd, BUILT), "".join(p + "\n" for p in log).encode())
    router = next(data for f, data in out if f["role"] == "router")
    write_bytes(os.path.join(ctx.wd, ROUTER_SUM), (hashlib.sha256(router).hexdigest() + "\n").encode())
    for f, data in out:
        write_bytes(full_path(ctx, f["path"]), data)
        print("wrote " + size_line(f, data))
    return 0


def built_log(wd):
    """Every root-relative path a build of this work dir ever wrote."""
    try:
        return [l for l in text_lines(read_bytes(os.path.join(wd, BUILT))) if l]
    except OSError:
        return []


# ---------- verify ----------

def body_numbered(ctx):
    return [(n, dec(l)) for n, l in enumerate(ctx.orig, 1) if n > ctx.fm_end]


def home(ctx):
    out = {}
    for f in ctx.cov["files"]:
        for it in f["items"]:
            if "block" in it and not it.get("dup"):
                out.setdefault(it["block"], f)
    return out


def block_of(ctx, line):
    return next((i for i, (s, e) in ctx.blocks.items() if s <= line <= e), None)


def block_items(f):
    return [it for it in f["items"] if "block" in it]


def router_file(ctx):
    return next(f for f in ctx.cov["files"] if f["role"] == "router")


def v1(ctx):
    out = []
    for f in ctx.cov["files"]:
        data, exp = disk(ctx, f), compose(ctx, f)
        if data is None:
            out.append(f"FAIL V1 {f['path']}: missing — run build")
        elif data != exp:
            la, lb = lines_of(data), lines_of(exp)
            n = next((i for i, (x, y) in enumerate(zip(la, lb), 1) if x != y), min(len(la), len(lb)) + 1)
            out.append(f"FAIL V1 {f['path']}:{n}: differs from its composition — rebuild")
    return out


def v2(ctx):
    ids = collections.Counter(b["id"] for b in ctx.cov["blocks"])
    out = [f"FAIL V2 coverage.json: duplicate block id {i}" for i, c in ids.items() if c > 1]
    prev = ctx.fm_end
    for b in sorted(ctx.cov["blocks"], key=lambda b: (b["start"], b["end"])):
        if b["start"] > prev + 1:
            out.append(f"FAIL V2 coverage.json: gap at lines {prev + 1}–{b['start'] - 1}")
        if b["start"] <= prev:
            out.append(f"FAIL V2 coverage.json: block {b['id']} overlaps lines {b['start']}–{min(prev, b['end'])}")
        prev = max(prev, b["end"])
    if prev < len(ctx.orig):
        out.append(f"FAIL V2 coverage.json: gap at lines {prev + 1}–{len(ctx.orig)} (body end)")
    return out


def v3(ctx):
    uses = collections.Counter(it["block"] for f in ctx.cov["files"] for it in block_items(f) if not it.get("dup"))
    out = [f"FAIL V3 coverage.json: block {i} unused" for i in ctx.blocks if uses[i] == 0]
    out += [f"FAIL V3 coverage.json: block {i} used {c} times" for i, c in uses.items() if c > 1]
    hm = home(ctx)
    for f in ctx.cov["files"]:
        for it in [it for it in block_items(f) if it.get("dup")]:
            out += dup_problems(ctx, f, it["block"], hm)
    return out


def dup_problems(ctx, f, bid, hm):
    s, e = ctx.blocks[bid]
    bad = [(f["role"] != "router", "dup outside the router"), (e - s + 1 > 3, "dup over 3 lines"),
           (hm.get(bid) is f, "dup in its own file")]
    return [f"FAIL V3 {f['path']}: block {bid} {msg}" for cond, msg in bad if cond]


def placed(ctx, f):
    data = b"".join(item_bytes(ctx, it, True) for it in f["items"] if "glue" in it or it.get("dup"))
    return collections.Counter(norm(l) for l in text_lines(data) if l.strip())


def fm_skip(ctx, f):
    return ctx.fm_end + len(ctx.cov["frontmatter_add"]) if f["role"] == "router" and ctx.fm_end else 0


def v4(ctx):
    expected = collections.Counter(norm(t) for _, t in body_numbered(ctx) if t.strip())
    actual, rows = collections.Counter(), []
    for f in ctx.cov["files"]:
        data = disk(ctx, f)
        lines = text_lines(data)[fm_skip(ctx, f):] if data is not None else []
        rows += [(f["path"], l) for l in lines if l.strip()]
        actual.update(norm(l) for l in lines if l.strip())
        actual.subtract(placed(ctx, f))
    actual = +actual
    lost, added = expected - actual, actual - expected
    out = [f"FAIL V4 {ORIG}: LOST {n}: {t.rstrip()[:120]}" for n, t in body_numbered(ctx) if take(lost, t)]
    return out[:40] + [f"FAIL V4 {p}: ADDED: {l[:120]}" for p, l in rows if take(added, l)][:40]


def take(counter, line):
    key = norm(line)
    if line.strip() and counter[key] > 0:
        counter[key] -= 1
        return True
    return False


def v5(ctx):
    orig = {}
    for n, t in body_numbered(ctx):
        orig.setdefault(norm(t), n)
    out = [f"FAIL V5 {g}:{k}: repeats original line {orig[norm(l)]}" for g, data in ctx.glue.items()
           for k, l in enumerate(text_lines(data), 1) if len(l.strip()) >= 20 and norm(l) in orig]
    for f in [f for f in ctx.cov["files"] if f["role"] != "router"]:
        n = sum(1 for it in f["items"] if "glue" in it for l in text_lines(ctx.glue[it["glue"]]) if l.strip())
        out += [f"WARN V5 {f['path']}: {n} glue lines (over 4)"] if n > 4 else []
    return out


def budget(f, n, unit, hard, warn):
    if n > hard:
        return [f"FAIL V6 {f['path']}: {n} {unit} over the hard budget {hard}"]
    return [f"WARN V6 {f['path']}: {n} {unit} over the target {warn}"] if n > warn else []


def v6(ctx):
    al, out = ctx.cov["allow"], []
    for f in ctx.cov["files"]:
        data = compose(ctx, f)
        if f["role"] == "router":
            body = dec(data[len(frontmatter(ctx)):])
            out += budget(f, len(body), "chars", al["router_max_chars"], al["router_warn_chars"])
        else:
            out += budget(f, len(data), "bytes", al["read_budget_bytes"], al["part_warn_bytes"])
    return out


def v7(ctx):
    hm, out = home(ctx), []
    for e in ctx.measure.get("substitution", []):
        f = hm.get(block_of(ctx, e["line"]))
        if f is not None and f["role"] != "router":
            out.append(f"FAIL V7 {f['path']}: substitution line {e['line']} outside the router: {e['text'][:80]}")
    return out + glue_subst(ctx)


def glue_subst(ctx):
    """Glue never carries an argument or shell form (the invoked router would expand it); a part or ref glue line
    never carries ${CLAUDE_…} either (it does not expand in a file the model Reads), nor a command's router."""
    args = arg_names(text_lines(b"".join(ctx.orig)), ctx.fm_end)
    every = [re.compile(p) for p in SUBST + [rf"\${re.escape(a)}\b" for a in args]]
    command = load_json(os.path.join(ctx.wd, "00-target.json")).get("kind") == "command"
    in_router = every if command else [p for p in every if "CLAUDE_" not in p.pattern]
    seen, out = set(), []
    for f in ctx.cov["files"]:
        pats = in_router if f["role"] == "router" else every
        for g in [it["glue"] for it in f["items"] if "glue" in it]:
            for k, l in enumerate(text_lines(ctx.glue[g]), 1):
                if (g, k) not in seen and any(p.search(l) for p in pats):
                    seen.add((g, k))
                    out.append(f"FAIL V7 {g}:{k}: substitution form in glue of {f['path']}: {l[:80]}")
    return out


def pointer_hits(ctx, data):
    out = []
    for p in ctx.cov["layout"]["pointer_prefixes"]:
        rx = re.compile(re.escape(p["prefix"]) + r"[^\s`'\")\]>]+")
        for n, l in enumerate(text_lines(data), 1):
            toks = [m.group(0).rstrip(".,;:") for m in rx.finditer(l)]
            out += [(n, t, full_path(ctx, os.path.join(p["base"], t[len(p["prefix"]):]))) for t in toks]
    return out


def v8(ctx):
    out = []
    for f in ctx.cov["files"]:
        data = disk(ctx, f)
        hits = pointer_hits(ctx, data) if data is not None else []
        out += [f"FAIL V8 {f['path']}:{n}: pointer {t} resolves to no file" for n, t, p in hits if not os.path.isfile(p)]
    return out


def v9(ctx):
    return orphans(ctx) + strays(ctx) + under_commands(ctx)


def orphans(ctx):
    named = {p for _, _, p in pointer_hits(ctx, disk(ctx, router_file(ctx)) or b"")}
    every = {p for f in ctx.cov["files"] for _, _, p in pointer_hits(ctx, disk(ctx, f) or b"")}
    out = []
    for f in ctx.cov["files"]:
        full = full_path(ctx, f["path"])
        if (f["role"] == "part" and full not in named) or (f["role"] == "ref" and full not in every):
            out.append(f"FAIL V9 {f['path']}: orphan — no {'router ' if f['role'] == 'part' else ''}pointer names it")
    return out


def strays(ctx):
    """A file an earlier build of this work dir wrote that coverage.json no longer lists; a pre-existing file never is."""
    known = {os.path.normpath(f["path"]) for f in ctx.cov["files"]}
    found = [p for p in built_log(ctx.wd) if os.path.normpath(p) not in known and os.path.isfile(full_path(ctx, p))]
    return [f"FAIL V9 {p}: stray — an earlier build wrote it, coverage.json no longer lists it" for p in found]


def under_commands(ctx):
    return [f"FAIL V9 {f['path']}: under a commands/ dir — every .md there registers a command"
            for f in ctx.cov["files"] if f["role"] != "router"
            and "commands" in os.path.normpath(f["path"]).split(os.sep)[:-1]]


def v10(ctx):
    out = [f"FAIL V10 coverage.json: only name: may be added ({s})"
           for s in ctx.cov["frontmatter_add"] if not re.match(r"^name: \S", s)]
    data = disk(ctx, router_file(ctx))
    if ctx.fm_end and data is not None and not data.startswith(frontmatter(ctx)):
        out.append(f"FAIL V10 {ctx.cov['layout']['router']}: frontmatter differs from the original")
    return out


def v11(ctx):
    out = []
    for e in ctx.cov["incoming"]:
        p = full_path(ctx, e["target"])
        if not os.path.isfile(p):
            out.append(f"FAIL V11 {e['target']}: missing (reader {e['from']})")
        elif e["kind"] == "heading" and e["heading"] not in [l.rstrip() for l in text_lines(read_bytes(p))]:
            out.append(f"FAIL V11 {e['target']}: heading \"{e['heading']}\" not found (reader {e['from']})")
    return out


def v12(ctx):
    hm, out = home(ctx), []
    rdir = os.path.dirname(full_path(ctx, ctx.cov["layout"]["router"]))
    for e in ctx.measure.get("file_relative", []):
        f = hm.get(block_of(ctx, e["line"]))
        if f is None or not os.path.exists(os.path.join(rdir, e["token"])):
            continue
        if not os.path.exists(os.path.join(os.path.dirname(full_path(ctx, f["path"])), e["token"])):
            out.append(f"FAIL V12 {f['path']}: file-relative reference {e['token']} ({ORIG}:{e['line']}) no longer resolves")
    return out


def this_step_unanchored(ctx, f, word):
    if word != "this step" or f["role"] != "ref":
        return False
    first = next((it["glue"] for it in f["items"] if "glue" in it), None)
    return first is None or not any(l.startswith("From ") for l in text_lines(ctx.glue[first]))


def v13(ctx):
    hm, out = home(ctx), []
    for e in ctx.measure.get("relative_wording", []):
        bid = block_of(ctx, e["line"])
        f = hm.get(bid)
        if f is None:
            continue
        ids = [it["block"] for it in block_items(f)]
        edge = (e["word"] in WORD_FIRST and ids[0] == bid) or (e["word"] in WORD_LAST and ids[-1] == bid)
        if edge or this_step_unanchored(ctx, f, e["word"]):
            out.append(f"WARN V13 {f['path']}: {ORIG}:{e['line']} '{e['word']}' — its referent may sit in another file")
    return out


def v14(ctx):
    out = []
    for f in ctx.cov["files"]:
        starts = [ctx.blocks[it["block"]][0] for it in block_items(f)]
        if any(b <= a for a, b in zip(starts, starts[1:])):
            out.append(f"WARN V14 {f['path']}: blocks out of original order")
    return out


CHECKS = (v1, v2, v3, v4, v5, v6, v7, v8, v9, v10, v11, v12, v13, v14)


def run_verify(wd):
    ctx = load(wd)
    findings = [line for check in CHECKS for line in check(ctx)]
    return findings, ["size " + size_line(f, compose(ctx, f)) for f in ctx.cov["files"]]


def cmd_verify(a):
    findings, sizes = run_verify(os.path.abspath(a.workdir))
    for line in findings + sizes:
        print(line)
    nf = sum(1 for l in findings if l.startswith("FAIL"))
    nw = sum(1 for l in findings if l.startswith("WARN"))
    print(f"verify: {nf} FAIL, {nw} WARN — {'fail' if nf else 'pass'}")
    return 3 if nf else 0


# ---------- state ----------

def fingerprint(wd):
    try:
        raw = read_bytes(os.path.join(wd, "coverage.json"))
        cov = json.loads(raw)
        return fp_hash(wd, raw, cov)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def maybe(path):
    try:
        return read_bytes(path)
    except OSError:
        return b"MISSING"


def fp_hash(wd, raw, cov):
    h = hashlib.sha256(raw)
    for f in sorted(cov["files"], key=lambda f: f["path"]):
        h.update(f["path"].encode() + b"\0" + maybe(os.path.join(cov["root"], f["path"])))
    for g in sorted({it["glue"] for f in cov["files"] for it in f["items"] if "glue" in it}):
        h.update(g.encode() + b"\0" + maybe(os.path.join(wd, g)))
    return h.hexdigest()


def field(wd, name, key):
    """The value of the first `KEY: value` line of a record, or None."""
    line = next((l for l in text_lines(maybe(os.path.join(wd, name))) if l.startswith(key + ":")), None)
    return line[len(key) + 1:].strip() if line is not None else None


def design_hash(wd):
    try:
        return hashlib.sha256(read_bytes(os.path.join(wd, "02-design.md"))).hexdigest()
    except OSError:
        return None


def built_in_place(wd, real):
    """A build into the target's own checkout: the target holds exactly the router the last build wrote, not drift."""
    return dec(maybe(os.path.join(wd, ROUTER_SUM))).strip() == hashlib.sha256(maybe(real)).hexdigest()


def r_drift(st, wd, fp):
    if st("03-build.md") == "done":
        return None
    real = load_json(os.path.join(wd, "00-target.json"))["realpath"]
    if maybe(real) == maybe(os.path.join(wd, ORIG)) or built_in_place(wd, real):
        return None
    return "stop", f"target changed since init: {real} differs from {ORIG} — start over with init --new"


def r_inventory(st, wd, fp):
    s = st("01-inventory.md")
    if s != "done":
        return "01", f"01-inventory.md: {s}"
    return ("stop", "01-inventory.md: VERDICT no-split — to split anyway: init <target> --new --threshold <n>"
            ) if no_split(wd) else None


def r_design(st, wd, fp):
    d, ap = st("02-design.md"), st("02-approval.md")
    if d != "done":
        return "02", f"02-design.md: {d}"
    seen = field(wd, "02-approval.md", "DESIGN")
    if ap == "rejected" and seen in (None, design_hash(wd)):
        return "02", "02-approval.md: rejected — redo § 1–7 per its answer"
    if ap == "rejected":
        return "02", "02-approval.md: rejected, 02-design.md changed since — owner gate again, § 8"
    if ap not in ("approved", "not-required"):
        return "02", f"02-approval.md: {ap} — § 8" + (": show the owner summary, wait" if ap == "pending-owner" else "")
    if seen != design_hash(wd):
        return "02", "02-approval.md: its DESIGN is not the current 02-design.md — owner gate again, § 8"
    return None


def r_build(st, wd, fp):
    s = st("03-build.md")
    if s != "done":
        return "03", f"03-build.md: {s}"
    if field(wd, "03-build.md", "DESIGN") != design_hash(wd):
        return "03", "03-build.md: built from an older design — build again"
    return None if os.path.isfile(os.path.join(wd, "coverage.json")) else ("03", "coverage.json missing")


def r_verify(st, wd, fp):
    try:
        findings = run_verify(wd)[0]
    except (CSError, OSError) as e:
        return "04", f"verify error: {e}"
    n = sum(1 for l in findings if l.startswith("FAIL"))
    if n:
        return "04", f"verify: {n} FAIL"
    acc = [l for l in text_lines(maybe(os.path.join(wd, "04-verify.txt"))) if l.startswith("accepted: ")]
    left = [w for w in findings if w.startswith("WARN") and not any(a.startswith("accepted: " + w) for a in acc)]
    return ("04", f"verify: {len(left)} WARN not accepted in 04-verify.txt") if left else None


def r_review(st, wd, fp):
    s = st("05-review.md")
    if s != "done":
        return "05", f"05-review.md: {s}"
    return None if field(wd, "05-review.md", "FINGERPRINT") == fp else ("05", "fingerprint stale")


def decide(wd, fp):
    st = lambda f: status(os.path.join(wd, f))  # noqa: E731
    if st("06-proof.md") == "done":
        return "complete", "06-proof.md: done — the run is complete"
    for rule in (r_drift, r_inventory, r_design, r_build, r_verify, r_review):
        hit = rule(st, wd, fp)
        if hit:
            return hit
    s = st("06-proof.md")
    return "06", "live run pending" if s == "partial" else f"06-proof.md: {s}"


def pick(cands):
    open_dirs = [c for c in cands if not finished(c)]
    return (open_dirs or cands or [None])[-1], open_dirs[:-1]


def cmd_state(a):
    others = []
    if a.workdir:
        wd = os.path.abspath(a.workdir)
    else:
        need(a.target, "state needs a target or --workdir")
        repo = repo_dir(a.repo)
        wd, others = pick(work_dirs(repo, os.path.realpath(target_path(a.target, repo))))
    if wd is None:
        print(json.dumps({"workdir": None, "phase": "init", "read": None,
                          "reason": "no unfinished work dir — run init", "fingerprint": None, "design": None}))
        return 0
    load_json(os.path.join(wd, "00-target.json"))
    fp = fingerprint(wd)
    phase, reason = decide(wd, fp)
    if others:
        phase, reason = "stop", (f"{len(others) + 1} unfinished work dirs: {', '.join(others + [wd])} — keep one: "
                                 "touch ABANDONED in each other dir, or start over with init --new")
    here = os.path.dirname(os.path.abspath(__file__))
    read = os.path.normpath(os.path.join(here, "..", "phases", PHASE_FILES[phase])) if phase in PHASE_FILES else None
    print(json.dumps({"workdir": wd, "phase": phase, "read": read, "reason": reason, "fingerprint": fp,
                      "design": design_hash(wd)}, ensure_ascii=False))
    return 0


# ---------- refs ----------

def path_rels(tgt, repo):
    rels = [tgt.get("rel_path")]
    given = os.path.relpath(tgt["path"], repo)
    rels += [given] if not given.startswith("..") else []
    return [r for k, r in enumerate(rels) if r and r not in rels[:k]]


def make_needles(tgt, meas, repo):
    rels = path_rels(tgt, repo)
    real = tgt["realpath"]
    base = f"{os.path.basename(os.path.dirname(real))}/SKILL.md" if tgt["kind"] == "skill" else os.path.basename(real)
    out: list[tuple[str, str, re.Pattern[str] | None]] = [("path", r, None) for r in rels]
    if rels and os.path.dirname(rels[0]):
        rx = re.escape(os.path.dirname(rels[0]) + "/") + r"[^\s`'\"]*[*{$]"
        out.append(("dirglob", rx, re.compile(rx)))
    inv = r"(?<![\w/.-])/" + re.escape(tgt["name"]) + r"(?![\w.-])"
    out += [("invocation", inv, re.compile(inv)), ("basename", base, None)]
    heads = [HEAD.match(s["text"]) for s in meas.get("sections", []) if 2 <= s["level"] <= 4]
    texts = [m.group(2).strip() for m in heads if m]
    labels = dict.fromkeys(m.group(1) for t in texts for m in [LABEL.match(t)] if m)
    key = "(?:" + "|".join(re.escape(k) for k in (base, "/" + tgt["name"])) + ")"
    out = [("label", lb, re.compile(key + r"[^.;|]{0,20}?(?<![\w.])" + re.escape(lb) + r"(?!\w|\.\w)"))
           for lb in labels] + out
    return out + [("heading", t, None) for t in texts if len(t) >= 12]


def line_hit(line, needles, md_keys, name_keys):
    """A heading label ("Step 8") counts only right after the target's /name or file name."""
    named = None
    for kind, needle, rx in needles:
        if kind == "label":
            named = any(k in line for k in name_keys) if named is None else named
            hit = named and bool(rx.search(line))
        elif kind == "heading":
            hit = needle in line and (md_keys is None or any(k in line for k in md_keys))
        else:
            hit = bool(rx.search(line)) if rx else needle in line
        if hit:
            return kind, needle
    return None


def keep_dir(root, path, skip, visited):
    if os.path.basename(path) in SKIP_DIRS or os.path.relpath(path, root) in SKIP_REL:
        return False
    try:
        st = os.stat(path)
    except OSError:
        return False
    key = (st.st_dev, st.st_ino)
    if key in visited or os.path.realpath(path) in skip:
        return False
    visited.add(key)
    return True


def walk(root, skip, visited):
    st = os.stat(root)
    visited.add((st.st_dev, st.st_ino))
    for dp, dns, fns in os.walk(root, followlinks=True):
        dns[:] = sorted(d for d in dns if keep_dir(root, os.path.join(dp, d), skip, visited))
        yield from (os.path.join(dp, n) for n in sorted(fns))


def file_text(path, skip):
    if os.path.realpath(path) in skip or not os.path.isfile(path) or os.path.getsize(path) > MAX_FILE:
        return None
    data = read_bytes(path)
    return None if b"\0" in data[:8192] else text_lines(data)


def scan(roots, needles, skip, keys, limit):
    md_keys, name_keys = keys
    hits, visited = [], set()
    for root in roots:
        for path in walk(root, skip, visited):
            lines = file_text(path, skip) or []
            keys = md_keys if path.endswith(".md") else None
            for n, l in enumerate(lines, 1):
                hit = line_hit(l, needles, keys, name_keys)
                hits += [{"file": path, "line": n, "kind": hit[0], "needle": hit[1], "text": l[:200]}] if hit else []
                if len(hits) >= limit:
                    return hits[:limit], True
    return hits, False


def cmd_refs(a):
    wd = os.path.abspath(a.workdir)
    tgt = load_json(os.path.join(wd, "00-target.json"))
    meas = load_json(os.path.join(wd, "01-measure.json"))
    repo = os.path.dirname(os.path.dirname(os.path.dirname(wd)))
    for r in a.root:
        need(os.path.isdir(r), f"--root {r}: not a dir")
    roots = [os.path.realpath(r) for r in [tgt.get("target_repo"), repo, *a.root] if r]
    roots = [r for k, r in enumerate(roots) if r not in roots[:k]]
    needles = make_needles(tgt, meas, repo)
    name_keys = [n for k, n, _ in needles if k == "basename"] + ["/" + tgt["name"]]
    hits, trunc = scan(roots, needles, {os.path.realpath(wd), tgt["realpath"]}, (name_keys + ["§"], name_keys), a.max)
    write_json(os.path.join(wd, "01-refs.json"), {"roots": roots, "needles": [{"kind": k, "needle": n} for k, n, _ in needles],
                                                  "hits": hits, "truncated": trunc})
    by = collections.Counter(h["kind"] for h in hits)
    counts = " · ".join(f"{k} {by[k]}" for k in REF_ORDER)
    print(f"refs: {len(hits)} hits in {len({h['file'] for h in hits})} files — {counts}")
    for d, (n, files) in per_dir(hits, roots):
        print(f"  {d}: {n} hits in {len(files)} files")
    if trunc:
        print(f"TRUNCATED at --max {a.max}: later dirs were not scanned — run refs again with a higher --max")
    return 0


def per_dir(hits, roots):
    """Hit and file counts per top dir of each root, largest first."""
    acc = collections.defaultdict(list)
    for h in hits:
        root = next((r for r in roots if h["file"].startswith(r + os.sep)), os.path.dirname(h["file"]))
        acc[f"{os.path.basename(root)}/{os.path.relpath(h['file'], root).split(os.sep)[0]}"].append(h["file"])
    return sorted(((d, (len(fs), set(fs))) for d, fs in acc.items()), key=lambda kv: (-kv[1][0], kv[0]))


# ---------- trace ----------

def read_jsonl(path):
    try:
        raw = read_bytes(path)
    except OSError as e:
        raise CSError(f"{path}: {e}") from e
    out, bad = [], 0
    for n, l in enumerate(text_lines(raw), 1):
        try:
            e = json.loads(l)
        except ValueError:
            bad += 1
            continue
        out += [(n, e)] if isinstance(e, dict) and not e.get("isSidechain") else []
    return out, bad


def last2(path):
    return "/".join(path.replace(os.sep, "/").split("/")[-2:])


def router_state(after, cov, tgt):
    router = cov["layout"]["router"]
    for _, e in after:
        att = e.get("attachment")
        skills = att.get("skills", []) if isinstance(att, dict) and att.get("type") == "invoked_skills" else []
        for s in skills:
            path = str(s.get("path", ""))
            name = tgt.get("name")
            if path.endswith(router) or path.endswith(last2(router)) or s.get("name") == name or (name and path.endswith(":" + name)):
                return "truncated" if TRUNC_MARK in str(s.get("content", "")) else "whole"
    return "absent"


def search_string(item):
    inp = item.get("input") or {}
    name = item.get("name")
    if name == "Read":
        return str(inp.get("file_path", ""))
    return str(inp.get("command", "")) if name == "Bash" else json.dumps(inp)


def touches(after, cov):
    files = [f for f in cov["files"] if f["role"] in ("part", "ref")]
    out = []
    for n, e in after:
        content = (e.get("message") or {}).get("content") if e.get("type") == "assistant" else None
        uses = [c for c in content if isinstance(c, dict) and c.get("type") == "tool_use"] if isinstance(content, list) else []
        for c in uses:
            s = search_string(c)
            out += [(n, c.get("name"), f["path"], f["role"]) for f in files if f["path"] in s or last2(f["path"]) in s]
    return out


def part_match(spec, path):
    base = os.path.basename(path)
    return spec in (path, base) or (len(spec) == 2 and spec.isdigit() and base[:2] == spec)


def verdict(router, touched, expect, done):
    reasons = [] if router == "whole" else [f"router {router}"]
    parts = [t for t in touched if t[3] == "part"]
    if not parts:
        reasons.append("no part read after the boundary")
    elif not part_match(expect, parts[0][2]):
        reasons.append(f"first part read is {parts[0][2]}, expected {expect}")
    reasons += [f"done part touched: {t[2]} (line {t[0]})" for t in parts if any(part_match(d, t[2]) for d in done)]
    return reasons


def cmd_trace(a):
    wd = os.path.abspath(a.workdir)
    cov, tgt = load_json(os.path.join(wd, "coverage.json")), load_json(os.path.join(wd, "00-target.json"))
    entries, bad = read_jsonl(a.transcript)
    bounds = [(n, e) for n, e in entries if e.get("type") == "system" and e.get("subtype") == "compact_boundary"]
    need(bounds, f"no compact boundary in {a.transcript}")
    bn, be = bounds[-1]
    print(f"boundary: line {bn} trigger {(be.get('compactMetadata') or {}).get('trigger', '?')}")
    print(f"skipped: {bad} unparseable lines" if bad else "skipped: 0 unparseable lines")
    after = [(n, e) for n, e in entries if n > bn]
    router = router_state(after, cov, tgt)
    print(f"router: {router}")
    touched = touches(after, cov)
    for t in touched:
        print(f"touch {t[0]} {t[1]} {t[2]} {t[3]}")
    reasons = verdict(router, touched, a.expect, a.done)
    print("verdict: pass" if not reasons else "verdict: fail — " + "; ".join(reasons))
    return 3 if reasons else 0


# ---------- CLI ----------

def parser():
    p = argparse.ArgumentParser(prog="check-split.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("init", description="Start a work dir for ONE target (a SKILL.md or a .md under a commands/ dir): "
                       "copy it to 00-original.md, write 00-target.json (kind, name, body size, verdict) and "
                       "01-measure.json (outline, substitution lines, @-imports, file-relative references, relative wording).")
    s.add_argument("target")
    s.add_argument("--repo")
    s.add_argument("--threshold", type=int, default=10000)
    s.add_argument("--new", action="store_true", help="abandon an unfinished work dir for the target")
    s.set_defaults(func=cmd_init)
    s = sub.add_parser("state", description="Find the target's work dir and decide the current phase from disk; "
                       "print {workdir, phase, read, reason, fingerprint}. Re-runs verify from phase 04 on. Looks in the "
                       "cwd repo, then in the target's own repo.")
    s.add_argument("target", nargs="?")
    s.add_argument("--workdir")
    s.add_argument("--repo")
    s.set_defaults(func=cmd_state)
    s = sub.add_parser("refs", description="Scan the target's repo, the session repo and every --root (links followed) "
                       "for lines naming the target's path, basename, /name, a dir pattern covering it, or one of its "
                       "headings; write 01-refs.json.")
    s.add_argument("workdir")
    s.add_argument("--root", action="append", default=[])
    s.add_argument("--max", type=int, default=REFS_MAX, help=f"stop after this many hits (default {REFS_MAX})")
    s.set_defaults(func=cmd_refs)
    add_rest(sub)
    return p


def add_rest(sub):
    s = sub.add_parser("build", description="Compose every file of coverage.json from blocks of 00-original.md and glue "
                       "files, byte-exact, and write it under root. Never deletes a file. Refuses (exit 2) before phases 01-02 are "
                       "done, a file that resolves outside root through a symlink, and an existing file no build "
                       "of this work dir wrote.")
    s.add_argument("workdir")
    s.set_defaults(func=cmd_build)
    s = sub.add_parser("verify", description="Run checks V1-V14 over coverage.json and the built files; one line per "
                       "finding, then sizes and a verdict line. Exit 3 on any FAIL.",
                       epilog=SCHEMA, formatter_class=argparse.RawDescriptionHelpFormatter)
    s.add_argument("workdir")
    s.set_defaults(func=cmd_verify)
    s = sub.add_parser("trace", description="Check a session transcript after a forced compaction: the router came back "
                       "whole, the first part read after the boundary is --expect, and no --done part was touched.")
    s.add_argument("transcript")
    s.add_argument("--workdir", required=True)
    s.add_argument("--expect", required=True)
    s.add_argument("--done", action="append", default=[])
    s.set_defaults(func=cmd_trace)


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        return a.func(a)
    except (CSError, OSError) as e:
        print(f"check-split: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
