#!/usr/bin/env python3
"""split-state.py — which part of a split skill or command is current. Python 3 stdlib only.

Canonical source: skills-agents `skills/dp-split-skill/scripts/split-state.py`; every shipped copy is byte-equal
(check-split.py verify V16). The router runs it; it prints ONE line:
  part <n>[ phase <p>]: <part file>[ + <ref file>]...   Read each file, whole
  section: <file>                                        (--section) the file that holds the heading
  complete                                               every part holds
  STOP: <reason>                                         exit 2 — never guess a part
Exit codes: 0 a line above · 2 STOP (bad table or usage, a check or command error, a record mismatch).
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
from typing import NoReturn

TABLE_FORMAT = """parts.tsv, one record per line, fields split by TAB; '#' lines and blank lines are skipped:
  name    <invoked name, e.g. dpf.plan>                         required
  record  git:<file> | <path relative to the cwd>               optional: the run record
  locate  <command>                                             optional: prints JSON or KEY=VALUE lines for checks
  loop    <first> <last> <phases command>                       optional: rows first..last repeat per phase;
                                                                the command prints every phase id, in order
  <n>     <part> <refs: comma list or -> <check>                rows 1..m in order
Paths are relative to the table's dir. A check runs in bash from the cwd with RECORD, PART, PHASE and every
locate variable in its environment: exit 0 = done, 1 = not done, anything else = STOP."""
TIMEOUT_S = 120
DIRECTIVES = ("name", "record", "locate", "loop")


class StateError(Exception):
    """A STOP: the router reports it and guesses nothing."""


def fail(msg) -> NoReturn:
    raise StateError(msg)


# ---------- table ----------

def parse_table(path):
    try:
        with open(path, encoding="utf8") as f:
            lines = f.read().splitlines()
    except OSError as e:
        fail(f"table {path}: {e}")
    t = {"dir": os.path.dirname(os.path.abspath(path)), "name": None, "record": None, "locate": None,
         "loops": [], "rows": []}
    for k, line in enumerate(lines, 1):
        if line.strip() and not line.startswith("#"):
            add_line(t, line.split("\t"), f"table {path}:{k}")
    check_table(t, path)
    return t


def add_line(t, f, where):
    if f[0] in ("name", "record", "locate") and len(f) == 2 and f[1]:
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
    if [r["n"] for r in t["rows"]] != list(range(1, len(t["rows"]) + 1)):
        fail(f"table {path}: rows must be numbered 1..m in order")
    taken = set()
    for lp in t["loops"]:
        span = set(range(lp["first"], lp["last"] + 1))
        if not 1 <= lp["first"] <= lp["last"] <= len(t["rows"]) or span & taken:
            fail(f"table {path}: loop {lp['first']}-{lp['last']} outside the rows or overlapping another loop")
        taken |= span


def full(t, rel):
    return os.path.abspath(os.path.join(t["dir"], rel))


# ---------- commands ----------

def sh(cmd, env, what):
    try:
        r = subprocess.run(["bash", "-c", cmd], env=env, capture_output=True, text=True, timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
        fail(f"{what} timed out after {TIMEOUT_S}s: {cmd}")
    except OSError as e:
        fail(f"{what} cannot run (bash: {e})")
    return r


def first_line(r):
    return next((l for l in (r.stderr + r.stdout).splitlines() if l.strip()), "no output")


def parse_vars(out):
    try:
        obj = json.loads(out)
    except ValueError:
        obj = None
    if isinstance(obj, dict):
        return {k: v if isinstance(v, str) else json.dumps(v) for k, v in obj.items()}
    pairs = [l.split("=", 1) if "=" in l else l.split(": ", 1) for l in out.splitlines()]
    return {p[0].strip(): p[1].strip().strip("'\"") for p in pairs if len(p) == 2 and p[0].strip().isidentifier()}


class Run:
    """One evaluation: the table, the record lines, and the lazily located variables."""

    def __init__(self, t, pin):
        self.t, self.pin, self.vars, self.order = t, pin, None, []
        self.record = record_path(t["record"]) if t["record"] else None
        self.lines = read_record(self.record) if self.record else None

    def env(self, n, p):
        if self.vars is None:
            self.vars = self.locate()
        extra = {"RECORD": self.record or "", "PART": str(n), "PHASE": p or ""}
        return {**os.environ, **self.vars, **extra}

    def locate(self):
        if not self.t["locate"]:
            return {}
        r = sh(self.t["locate"], dict(os.environ), "locate")
        if r.returncode != 0:
            fail(f"locate exited {r.returncode}: {first_line(r)}")
        return parse_vars(r.stdout)

    def holds(self, row, p):
        if self.lines is not None and done_line(row["n"], p) not in self.lines:
            return False
        r = sh(row["check"], self.env(row["n"], p), f"part {row['n']} check")
        if r.returncode not in (0, 1):
            fail(f"part {row['n']} check exited {r.returncode} ({first_line(r)}): {row['check']}")
        return r.returncode == 0

    def phases(self, lp):
        r = sh(lp["phases"], self.env(lp["first"], None), "phases command")
        if r.returncode != 0:
            fail(f"phases command exited {r.returncode} ({first_line(r)}): {lp['phases']}")
        order = r.stdout.split()
        if self.pin and self.pin not in order:
            fail(f"--phase {self.pin}: not a phase of {lp['phases']} ({' '.join(order) or 'none'})")
        self.order = order
        return [self.pin] if self.pin else order


# ---------- record ----------

def record_path(spec):
    if not spec.startswith("git:"):
        return os.path.abspath(spec)
    try:
        r = subprocess.run(["git", "rev-parse", "--git-path", spec[4:]], capture_output=True, text=True)
    except OSError as e:
        fail(f"record {spec}: git cannot run ({e})")
    if r.returncode != 0:
        fail(f"record {spec}: not inside a git repo ({first_line(r)})")
    return os.path.abspath(r.stdout.strip())


def read_record(path):
    try:
        with open(path, encoding="utf8") as f:
            return [l.rstrip("\n") for l in f]
    except FileNotFoundError:
        return None
    except OSError as e:
        fail(f"record {path}: {e}")


def write_record(path, lines):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf8") as f:
        f.write("".join(l + "\n" for l in lines))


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


def later(run, cur, line):
    """A `part j done[ phase q]` line after the current part (n, p): it no longer counts once n is current."""
    w = line.split()
    if len(w) not in (3, 5) or w[0] != "part" or not w[1].isdigit() or w[2] != "done":
        return False
    j, q, (n, p) = int(w[1]), w[4] if len(w) == 5 else None, cur
    if p is None or q is None:
        return j >= n
    rank = {x: i for i, x in enumerate(run.order)}
    return rank.get(q, -1) > rank.get(p, -1) or (q == p and j >= n)


def drop_stale(run, cur):
    """An earlier part is current again → every later part counts as not done."""
    keep = [l for l in run.lines if not later(run, cur, l)]
    if keep != run.lines:
        run.lines = keep
        write_record(run.record, keep)


def report(run, cur):
    if cur is None:
        if run.lines is not None and run.lines[-1:] != ["complete"]:
            write_record(run.record, run.lines + ["complete"])
        return "complete"
    if run.lines is not None:
        drop_stale(run, cur)
    row = run.t["rows"][cur[0] - 1]
    files = [full(run.t, row["part"])] + [full(run.t, r) for r in row["refs"]]
    head = f"part {cur[0]}" + (f" phase {cur[1]}" if cur[1] else "")
    return f"{head}: " + " + ".join(files)


# ---------- modes ----------

def finished(run):
    """True when the run record ends with `complete`; STOP when the table names a record that is missing."""
    if run.record and run.lines is None:
        fail(f"no run record {run.record} — a fresh run starts with /{run.t['name']} typed (then --start)")
    return bool(run.lines) and run.lines[-1] == "complete"


def query(t, pin):
    run = Run(t, pin)
    return "complete" if finished(run) else report(run, current(run))


def start(t, pin):
    if t["record"]:
        stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        write_record(record_path(t["record"]), [f"run {stamp} /{t['name']}"])
    return query(t, pin)


def done(t, n, pin):
    run = Run(t, pin)
    if finished(run):
        return "complete"
    cur = current(run)
    if cur is None or cur[0] != n:
        return already_done(run, cur, n)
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
    return report(run, nxt)


def already_done(run, cur, n):
    """--done N again (a retry): N holds already → the current line; else N is not the current part → STOP."""
    if run.lines is None or any(l.startswith(f"part {n} done") for l in run.lines):
        return report(run, cur)
    fail(f"--done {n}: part {cur[0] if cur else 'none (complete)'} is current, not {n}")


def section(t, heading):
    want = heading.rstrip()
    files = list(dict.fromkeys(f for r in t["rows"] for f in [r["part"]] + r["refs"]))
    hits = [f for f in files if has_heading(full(t, f), want)]
    if len(hits) != 1:
        fail(f"section '{want}' found in {len(hits)} files" + (": " + ", ".join(hits) if hits else ""))
    return "section: " + full(t, hits[0])


def has_heading(path, want):
    try:
        with open(path, encoding="utf8") as f:
            lines = [l.rstrip() for l in f]
    except OSError as e:
        fail(f"part {path}: {e}")
    return want in lines or any(l.startswith("#") and l.startswith(want) for l in lines)


# ---------- CLI ----------

def parser():
    p = argparse.ArgumentParser(prog="split-state.py", description=__doc__, epilog=TABLE_FORMAT,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("table")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--start", action="store_true", help="a fresh run: write the run record, then decide")
    g.add_argument("--done", type=int, metavar="N", help="part N ended: record it, then decide")
    g.add_argument("--section", metavar="HEADING", help="print the part or ref that holds this heading")
    p.add_argument("--phase", metavar="P", help="the loop phase: pins the loop to P (a caller scoped to one phase)")
    return p


def main(argv=None):
    a = parser().parse_args(argv)
    try:
        t = parse_table(a.table)
        if a.phase and not t["loops"]:
            fail("--phase given, but the table has no loop")
        line = (section(t, a.section) if a.section else start(t, a.phase) if a.start
                else done(t, a.done, a.phase) if a.done is not None else query(t, a.phase))
    except StateError as e:
        print(f"STOP: {e}")
        return 2
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
