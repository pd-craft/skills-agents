#!/usr/bin/env python3
"""split-state.py — which part of a split skill or command is current. Python 3 stdlib only.

Canonical source: skills-agents `skills/dp-split-skill/scripts/split-state.py`; every shipped copy is byte-equal
(check-split.py verify V16). The router runs it; it prints ONE line:
  part <n>[ phase <p>]: <part file>[ + <ref file>]...   Read each file, whole
  section: <file>[ + <ref file>]...                     (--section) the file that holds the heading
  complete                                               every part holds
  STOP: <reason>                                         exit 2 — never guess a part
Exit codes: 0 a line above · 2 STOP (bad table or usage, a check or command error, a record mismatch, an I/O error).
Run it from the project root: the record is the cwd checkout's.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from typing import NoReturn

TABLE_FORMAT = """parts.tsv, one record per line, fields split by TAB; '#' lines and blank lines are skipped:
  name    <invoked name, e.g. dpf.plan>                         required
  record  git:<file>                                            optional: the run record, in the cwd's git dir
  locate  <command>                                             optional: prints JSON or KEY=VALUE lines for checks
  inputs  <command>                                             optional: prints what identifies the run's inputs;
                                                                --start hashes it into the record header
  loop    <first> <last> <phases command>                       optional: rows first..last repeat per phase;
                                                                the command prints every phase id, in order
  <n>     <part> <refs: comma list or -> <check>                rows 1..m in order
Paths are relative to the table's dir. A check runs in bash from the cwd with RECORD, PART, PHASE and every
locate variable in its environment: exit 0 = done, 1 = not done, anything else = STOP.
Record: line 1 `run <UTC> /<name> branch=<b> args=<sha256[:12] of the args> [inputs=<sha256[:12] of the inputs output>]
[phase=<p>]`, then `part N done[ phase P]` lines, `complete` last. --start on a record of the same command, branch, args,
inputs and pin that is not complete resumes it; other args or inputs → STOP: the user picks --restart (a fresh
record) or --resume (the header takes the new args and inputs; its start stamp and part lines stay). The record's
mtime is kept at its <UTC> (the run's start): a check `test F -nt "$RECORD"` holds only for a file written in this
run."""
BUDGET_S = 60
LINE_MAX = 300
DIRECTIVES = ("name", "record", "locate", "inputs", "loop")
RECORD_RE = re.compile(r"^git:[\w.:-]+$")
DONE_RE = re.compile(r"^part (\d+) done(?: phase (\S+))?$")
STEP_RE = re.compile(r"^(\d+)\. \*\*(.+?)\*\*")
HEADING_RE = re.compile(r"^#{1,6} +(.+?)\s*$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")


class StateError(Exception):
    """A STOP: the router reports it and guesses nothing."""


def fail(msg) -> NoReturn:
    raise StateError(msg)


# ---------- table ----------

def parse_table(path):
    try:
        with open(path, encoding="utf8", errors="replace") as f:
            lines = f.read().splitlines()
    except (OSError, ValueError) as e:
        fail(f"table {path}: {e}")
    t = {"dir": os.path.dirname(os.path.abspath(path)), "name": None, "record": None, "locate": None, "inputs": None,
         "loops": [], "rows": []}
    for k, line in enumerate(lines, 1):
        if line.strip() and not line.startswith("#"):
            add_line(t, line.split("\t"), f"table {path}:{k}")
    check_table(t, path)
    return t


def add_line(t, f, where):
    if f[0] in ("name", "record", "locate", "inputs") and len(f) == 2 and f[1]:
        t[f[0]] = f[1]
    elif f[0] == "loop" and len(f) == 4 and f[1].isdigit() and f[2].isdigit():
        t["loops"].append({"first": int(f[1]), "last": int(f[2]), "phases": f[3]})
    elif f[0].isdigit() and len(f) == 4 and f[1] and f[3]:
        refs = [] if f[2] in ("", "-") else [r.strip() for r in f[2].split(",") if r.strip()]
        t["rows"].append({"n": int(f[0]), "part": f[1], "refs": refs, "check": f[3]})
    else:
        fail(f"{where}: not a {'/'.join(DIRECTIVES)} line nor a <n> <part> <refs> <check> row")


def check_table(t, path):
    if not t["name"]:
        fail(f"table {path}: no name line")
    if t["record"] and not RECORD_RE.match(t["record"]):
        fail(f"table {path}: record must be git:<name> (the cwd checkout's git dir), not {t['record']}")
    check_rows(t, path)
    taken = set()
    for lp in t["loops"]:
        span = set(range(lp["first"], lp["last"] + 1))
        if not 1 <= lp["first"] <= lp["last"] <= len(t["rows"]) or span & taken:
            fail(f"table {path}: loop {lp['first']}-{lp['last']} outside the rows or overlapping another loop")
        taken |= span


def check_rows(t, path):
    if not t["rows"] or [r["n"] for r in t["rows"]] != list(range(1, len(t["rows"]) + 1)):
        fail(f"table {path}: no part rows, or rows not numbered 1..m in order")
    missing = [f for r in t["rows"] for f in [r["part"]] + r["refs"] if not os.path.isfile(full(t, f))]
    if missing:
        fail(f"table {path}: part or ref missing: {', '.join(missing)}")


def full(t, rel):
    return os.path.abspath(os.path.join(t["dir"], rel))


# ---------- commands ----------

def sh(cmd, env, what, deadline):
    """Run a command in its own process group; past the call's one time budget, kill the group and STOP."""
    left = deadline - time.monotonic()
    if left <= 0:
        fail(f"{what} not run: the {BUDGET_S}s time budget of this call is spent: {cmd}")
    try:
        p = subprocess.Popen(["bash", "-c", cmd], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             encoding="utf8", errors="replace", start_new_session=True)
    except OSError as e:
        fail(f"{what} cannot run (bash: {e})")
    try:
        out, err = p.communicate(timeout=left)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.wait()
        fail(f"{what} killed: the {BUDGET_S}s time budget of this call is spent: {cmd}")
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def first_line(r):
    return next((l for l in (r.stderr + r.stdout).splitlines() if l.strip()), "no output")[:200]


def parse_vars(out):
    try:
        obj = json.loads(out)
    except ValueError:
        obj = None
    if isinstance(obj, dict):
        return {k: v if isinstance(v, str) else json.dumps(v) for k, v in obj.items()}
    pairs = [l.split("=", 1) if "=" in l else l.split(": ", 1) for l in out.splitlines()]
    return {p[0].strip(): p[1].strip().strip("'\"") for p in pairs if len(p) == 2 and p[0].strip().isidentifier()}


def locate(t, deadline):
    if not t["locate"]:
        return {}
    r = sh(t["locate"], dict(os.environ), "locate", deadline)
    if r.returncode != 0:
        fail(f"locate exited {r.returncode}: {first_line(r)}")
    found = parse_vars(r.stdout)
    if not found:
        fail(f"locate printed no variables ({first_line(r)}): {t['locate']}")
    return found


def inputs_digest(t):
    """sha256[:12] of what the inputs command prints, locate's variables in its environment; None without one."""
    if not t["inputs"]:
        return None
    deadline = time.monotonic() + BUDGET_S
    r = sh(t["inputs"], {**os.environ, **locate(t, deadline)}, "inputs command", deadline)
    if r.returncode != 0:
        fail(f"inputs command exited {r.returncode} ({first_line(r)}): {t['inputs']}")
    return hashlib.sha256(r.stdout.encode()).hexdigest()[:12]


class Run:
    """One evaluation: the table, the record lines, and the lazily located variables."""

    def __init__(self, t, pin):
        self.t, self.pin, self.vars, self.order = t, pin, None, []
        self.deadline = time.monotonic() + BUDGET_S
        self.record = record_path(t["record"]) if t["record"] else None
        self.lines = read_record(self.record) if self.record else None
        if self.lines is not None:
            self.pin = check_header(self, pin)
            pin_mtime(self.record, self.lines)

    def env(self, n, p):
        if self.vars is None:
            self.vars = self.locate()
        extra = {"RECORD": self.record or "", "PART": str(n), "PHASE": p or ""}
        return {**os.environ, **self.vars, **extra}

    def locate(self):
        return locate(self.t, self.deadline)

    def holds(self, row, p):
        if self.lines is not None and done_line(row["n"], p) not in self.lines:
            return False
        r = sh(row["check"], self.env(row["n"], p), f"part {row['n']} check", self.deadline)
        if r.returncode not in (0, 1):
            fail(f"part {row['n']} check exited {r.returncode} ({first_line(r)}): {row['check']}")
        return r.returncode == 0

    def phases(self, lp):
        r = sh(lp["phases"], self.env(lp["first"], None), "phases command", self.deadline)
        if r.returncode != 0:
            fail(f"phases command exited {r.returncode} ({first_line(r)}): {lp['phases']}")
        order = r.stdout.split()
        if not order:
            fail(f"phases command printed no phase: {lp['phases']}")
        if self.pin and self.pin not in order:
            fail(f"--phase {self.pin}: not a phase of {lp['phases']} ({' '.join(order) or 'none'})")
        self.order = order
        return [self.pin] if self.pin else order


# ---------- record ----------

def git(*args):
    try:
        return subprocess.run(["git", *args], capture_output=True, encoding="utf8", errors="replace")
    except OSError as e:
        fail(f"git cannot run ({e})")


def record_path(spec):
    r = git("rev-parse", "--git-path", spec[4:])
    if r.returncode != 0:
        fail(f"record {spec}: not inside a git repo ({first_line(r)})")
    return os.path.abspath(r.stdout.strip())


def branch():
    r = git("symbolic-ref", "--short", "-q", "HEAD")
    return r.stdout.strip() if r.returncode == 0 else "HEAD"


def header(t, pin, args):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    digest = hashlib.sha256(" ".join((args or "").split()).encode()).hexdigest()[:12]
    inputs = inputs_digest(t)
    return (f"run {stamp} /{t['name']} branch={branch()} args={digest}" + (f" inputs={inputs}" if inputs else "")
            + (f" phase={pin}" if pin else ""))


def header_fields(line):
    w = line.split()
    if len(w) < 4 or w[0] != "run" or not w[2].startswith("/"):
        return None
    return {"name": w[2][1:], **dict(x.split("=", 1) for x in w[3:] if "=" in x)}


def check_header(run, pin):
    """The record is this command's run on this branch; returns the pin: --phase, else the one the record keeps."""
    h, name = header_fields(run.lines[0] if run.lines else ""), run.t["name"]
    if h is None or "branch" not in h:
        fail(f"record {run.record}: no run header — /{name} typed starts a run (--start)")
    if h["name"] != name or h["branch"] != branch():
        fail(f"record {run.record} is a run of /{h['name']} on branch {h['branch']}, not /{name} on {branch()} — "
             f"/{name} typed starts a run here (--start)")
    if pin and h.get("phase") != pin:
        fail(f"--phase {pin}: the run is pinned to phase {h.get('phase') or 'none'} — /{name} typed starts a new run")
    return pin or h.get("phase")


def read_record(path):
    try:
        with open(path, encoding="utf8", errors="replace") as f:
            return [l.rstrip("\n") for l in f]
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        fail(f"record {path}: {e}")


def write_record(path, lines):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf8") as f:
        f.write("".join(l + "\n" for l in lines))
    pin_mtime(path, lines)


def pin_mtime(path, lines):
    """Keep the record's mtime at its header's UTC stamp, the run's start: `test F -nt "$RECORD"` = written in this run."""
    try:
        start = datetime.datetime.strptime(lines[0].split()[1], "%Y-%m-%dT%H:%M:%SZ")
    except (IndexError, ValueError):
        return
    t = start.replace(tzinfo=datetime.timezone.utc).timestamp()
    if os.path.getmtime(path) != t:
        os.utime(path, (t, t))


def done_line(n, p):
    return f"part {n} done" + (f" phase {p}" if p else "")


# ---------- decide ----------

def loop_of(t, n):
    return next((lp for lp in t["loops"] if lp["first"] <= n <= lp["last"]), None)


def current(run):
    """The first part whose row fails, as (n, phase or None); None when every row holds."""
    t, n = run.t, 1
    while n <= len(t["rows"]):
        lp = loop_of(t, n)
        hit = in_loop(run, lp) if lp else (None if run.holds(t["rows"][n - 1], None) else (n, None))
        if hit:
            return hit
        n = lp["last"] + 1 if lp else n + 1
    return None


def in_loop(run, lp):
    for p in run.phases(lp):
        for row in run.t["rows"][lp["first"] - 1:lp["last"]]:
            if not run.holds(row, p):
                return row["n"], p
    return None


def pos(run, n, p):
    """Run order of part n in phase p: rows before a loop < each loop phase in phase order < rows after the loop."""
    lp = loop_of(run.t, n)
    return (lp["first"] if lp else n, run.order.index(p) if lp and p in run.order else -1, n)


def recorded(run, key, after):
    """The record's `part N done` lines at (after=False: at or after) or strictly after the run position key."""
    hits = [DONE_RE.match(l) for l in run.lines or []]
    return [m.group(0) for m in hits if m and (pos(run, int(m.group(1)), m.group(2)) > key
                                               or not after and pos(run, int(m.group(1)), m.group(2)) == key)]


def settle(run, cur, drop):
    """An earlier part is current again: --done drops the later lines; a query writes nothing and STOPs."""
    stale = recorded(run, pos(run, *cur), not drop)
    if stale and drop:
        run.lines = [l for l in run.lines if l not in stale]
        write_record(run.record, run.lines)
    elif stale:
        fail(f"{label(cur)} no longer holds, but the record has `{stale[-1]}` after it — restore its output and "
             f"run this again, or redo part {cur[0]} and run --done {cur[0]} (that drops the later lines)")


def label(cur):
    return f"part {cur[0]}" + (f" phase {cur[1]}" if cur[1] else "")


def report(run, cur, drop=False):
    if cur is None:
        if run.lines is not None and run.lines[-1:] != ["complete"]:
            write_record(run.record, run.lines + ["complete"])
        return "complete"
    if run.lines is not None:
        settle(run, cur, drop)
    row = run.t["rows"][cur[0] - 1]
    files = [full(run.t, row["part"])] + [full(run.t, r) for r in row["refs"]]
    return f"{label(cur)}: " + " + ".join(files)


# ---------- modes ----------

def finished(run):
    """True when the run record ends with `complete`; STOP when the table names a record that is missing."""
    if run.record and run.lines is None:
        fail(f"no run record {run.record} — a fresh run starts with /{run.t['name']} typed (then --start)")
    return bool(run.lines) and run.lines[-1] == "complete"


def query(t, pin):
    run = Run(t, pin)
    return "complete" if finished(run) else report(run, current(run))


def start(t, pin, args, mode):
    """A typed run; mode start | restart | resume (typed_record)."""
    if t["record"]:
        path, head = record_path(t["record"]), header(t, pin, args)
        old = read_record(path) or [""]
        new = typed_record(t["name"], old, head, mode)
        if new != old:
            write_record(path, new)
    return query(t, pin)


def typed_record(name, old, head, mode):
    """The record a typed run leaves. An open run: not complete, same command, branch and pin. --restart, or no
    open run → a fresh record; the same args and inputs → kept; other ones → --resume puts them in the header after
    the run's start stamp, --start STOPs (the user picks)."""
    is_open = old[-1] != "complete" and same_run(old[0], head)
    if mode == "resume" and not is_open:
        fail(f"--resume: no unfinished run of /{name} on this branch to keep — /{name} typed starts one (--start)")
    if mode == "restart" or not is_open:
        return [head]
    if old[0].split()[2:] == head.split()[2:]:
        return old
    if mode == "resume":
        return [" ".join(old[0].split()[:2] + head.split()[2:])] + old[1:]
    fail(differs(name, old, head))


def same_run(old_head, head):
    """Same command, branch and pin: a retype of the same work, whatever its args and inputs."""
    a, b = header_fields(old_head), header_fields(head)
    return a is not None and all(a.get(k) == b.get(k) for k in ("name", "branch", "phase"))


def differs(name, old, head):
    a, b = header_fields(old[0]), header_fields(head)
    which = " and ".join(k for k in ("args", "inputs") if a.get(k) != b.get(k))
    last = next((l for l in reversed(old) if DONE_RE.match(l)), None)
    return (f"an unfinished run of /{name} ({'last: ' + last if last else 'no part done'}) has other {which} — "
            "ask the user: start over → --restart, keep that run → --resume, in place of --start")


def done(t, n, pin, phase):
    run = Run(t, pin)
    if finished(run):
        return "complete"
    cur = current(run)
    if cur is None or cur != (n, phase or cur[1]):
        return already_done(run, cur, n, phase)
    return advance(run, cur)


def advance(run, cur):
    """Count the current part done, decide again; write the record only when the part's own check now holds."""
    if run.lines is not None:
        run.lines = run.lines + [done_line(*cur)]
    nxt = current(run)
    if nxt == cur:
        fail(f"part {cur[0]} ended, but its check still fails: {run.t['rows'][cur[0] - 1]['check']}")
    if run.lines is not None:
        write_record(run.record, run.lines)
    return report(run, nxt, drop=True)


def already_done(run, cur, n, phase):
    """--done N [--in P] again (a retry): N (in P) is recorded or behind the current part → the current line;
    else N is not the current part → STOP."""
    if run.lines is not None:
        retry = any(l == done_line(n, phase) or not phase and l.startswith(f"part {n} done") for l in run.lines)
    else:
        retry = cur is None or n < cur[0] or loop_of(run.t, n) is not None
    if retry:
        return report(run, cur)
    fail(f"--done {n}{' --in ' + phase if phase else ''}: {label(cur) if cur else 'none (complete)'} is current")


def section(t, heading):
    """The one part or ref holding the heading, printed with its table row's refs as a part line prints them."""
    want = re.sub(r"^#+\s*", "", heading.strip())
    if not want:
        fail("--section given an empty heading: name the heading to run")
    files = list(dict.fromkeys(f for r in t["rows"] for f in [r["part"]] + r["refs"]))
    level = {f: match_level(full(t, f), want) for f in files}
    best = max(level.values())
    hits = [f for f in files if best and level[f] == best]
    if len(hits) != 1:
        fail(f"section '{want}' found in {len(hits)} files" + (": " + ", ".join(hits) if hits else
                                                              ": no part or ref has it as a heading or step label "
                                                              "(a cited rule is read where it stands, not run)"))
    row = next((r for r in t["rows"] if r["part"] == hits[0]), {"refs": []})
    return "section: " + " + ".join(full(t, f) for f in [hits[0]] + row["refs"])


def labels(line):
    """(label, rank) pairs: a heading's text (rank 2); a top-level list step `N. **Label**` (rank 0): the line, its
    label and `Step N`."""
    m, s = HEADING_RE.match(line), STEP_RE.match(line)
    return [(m.group(1), 2)] if m else [(x, 0) for x in (line.strip(), s.group(2), f"Step {s.group(1)}")] if s else []


def unfenced(lines):
    """The lines outside code fences; a fence closes on a line of its own character, at least as long as its opener."""
    fence = ""
    for line in lines:
        m = FENCE_RE.match(line)
        if not fence and m:
            fence = m.group(1)
        elif fence:
            fence = "" if re.fullmatch(re.escape(fence[0]) + "{%d,}" % len(fence), line.strip()) else fence
        else:
            yield line


def match_level(path, want):
    """4 = a heading equals want, 3 = a heading starts with it, 2 and 1 = the same for a list label, 0 = none.
    A start ends at a boundary: `Step 1` matches neither `Step 10` nor `Step 1.5`. Fenced lines are skipped."""
    try:
        with open(path, encoding="utf8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError as e:
        fail(f"part {path}: {e}")
    prefix = re.compile(re.escape(want) + r"(?!\w|\.\d)")
    return max([0] + [rank + (2 if x == want else 1) for line in unfenced(lines) for x, rank in labels(line)
                      if x == want or prefix.match(x)])


# ---------- CLI ----------

class Parser(argparse.ArgumentParser):
    def error(self, message) -> NoReturn:
        fail(f"usage: {message} (--help)")


def parser():
    p = Parser(prog="split-state.py", description=__doc__, epilog=TABLE_FORMAT,
               formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("table")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--start", action="store_true",
                   help="typed: resume the same unfinished run (other args/inputs → STOP), else start one")
    g.add_argument("--restart", action="store_true", help="typed, the user asks to start over: a fresh record")
    g.add_argument("--resume", action="store_true",
                   help="typed, the user keeps an unfinished run: its header takes the new args/inputs")
    g.add_argument("--done", type=int, metavar="N", help="part N ended: record it, then decide")
    g.add_argument("--section", metavar="HEADING", help="print the part or ref that holds this heading")
    p.add_argument("--args", metavar="TEXT", help="with --start/--restart/--resume: the arguments typed after /<name>")
    p.add_argument("--in", dest="in_phase", metavar="P", help="with --done: the loop phase its state line named")
    p.add_argument("--phase", metavar="P", help="the loop phase: pins the loop to P (a caller scoped to one phase)")
    return p


def decide(a):
    t = parse_table(a.table)
    if a.phase and not t["loops"]:
        fail("--phase given, but the table has no loop")
    if a.section is not None:
        return section(t, a.section)
    if a.start or a.restart or a.resume:
        return start(t, a.phase, a.args, "restart" if a.restart else "resume" if a.resume else "start")
    return done(t, a.done, a.phase, a.in_phase) if a.done is not None else query(t, a.phase)


def main(argv=None):
    try:
        line = decide(parser().parse_args(argv))
    except (StateError, OSError) as e:
        print(f"STOP: {e}"[:LINE_MAX])
        return 2
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
