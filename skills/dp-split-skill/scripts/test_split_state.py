"""Tests for split-state.py (unittest). Run from the skill dir:
python3 -m unittest discover -s scripts -p 'test_*.py'
"""
import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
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

    def p(self, name):
        return os.path.join(self.repo, "p", name)

    def table(self, rows=ROWS, loops=(), record=True, locate=LOCATE):
        head = ["name\tdemo"] + (["record\tgit:demo-run"] if record else []) + ([f"locate\t{locate}"] if locate else [])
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

    def record(self, *lines):
        write(self.rec, "".join(l + "\n" for l in ("run 2026-01-01T00:00:00Z /demo",) + lines))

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
        self.assertRegex(lines[0], r"^run \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ /demo$")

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

    def test_s10_stale_dropped(self):
        self.table()
        self.record("part 1 done", "part 2 done", "part 3 done")
        self.touch("a", "c")
        self.assertEqual(self.st(), (0, self.part(2, "r.md")))
        lines = self.lines()
        self.assertIn("part 1 done", lines)
        self.assertNotIn("part 2 done", lines)
        self.assertNotIn("part 3 done", lines)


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
                 ("name\tdemo\nloop\t4\t9\tx\n" + "".join(f"{i}\t" + row for i in range(1, 5)), "outside the rows")]
        for text, want in cases:
            self.raw_table(text)
            code, out = self.st()
            self.assertEqual(code, 2, text)
            self.assertTrue(out.startswith("STOP: table "), out)
            self.assertIn(want, out)

    def test_s17_timeout(self):
        mod = load_module()
        setattr(mod, "TIMEOUT_S", 1)
        rows = list(ROWS)
        rows[0] = ("01.md", "-", "sleep 3")
        self.table(rows, record=False)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = mod.main([self.p("parts.tsv")])
        self.assertEqual(code, 2)
        self.assertIn("timed out", buf.getvalue())

    def test_s18_shipped_copies_equal(self):
        mod = load_module()
        self.assertTrue(callable(mod.parse_table))
        for word in ("name", "record", "locate", "loop"):
            self.assertIn(word, mod.TABLE_FORMAT)


if __name__ == "__main__":
    unittest.main()
