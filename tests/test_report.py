import json
import os
import shutil
import sys
import unittest
from itertools import count

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.adapters import CreditSource  # noqa: E402
from rwkit.economy import load_profile  # noqa: E402
from rwkit.guard import run_guard  # noqa: E402
from rwkit.report import ReportWriter  # noqa: E402

MAP = os.path.join(ROOT, "examples", "map_example.json")
_counter = count(1)


def workspace_tmpdir():
    base = os.path.join(ROOT, ".tmp_tests")
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, "case_%d_%d" % (os.getpid(), next(_counter)))
    os.makedirs(path, exist_ok=True)
    return path


def cleanup(path):
    shutil.rmtree(path, ignore_errors=True)
    try:
        os.rmdir(os.path.dirname(path))
    except OSError:
        pass


class StaticSource(CreditSource):
    def __init__(self, value):
        self.value = value

    def read(self):
        return self.value


class ReportTest(unittest.TestCase):
    def test_write_jsonl(self):
        d = workspace_tmpdir()
        try:
            path = os.path.join(d, "guard.jsonl")
            writer = ReportWriter(path)
            writer.write({"index": 1, "ok": False, "reason": "x"})
            writer.write({"index": 2, "ok": True, "reason": ""})
            with open(path, "r", encoding="utf-8") as f:
                lines = [json.loads(line) for line in f if line.strip()]
            self.assertEqual(len(lines), 2)
            self.assertEqual(lines[0]["seq"], 1)
            self.assertEqual(lines[1]["seq"], 2)
            self.assertIn("t", lines[0])
        finally:
            cleanup(d)

    def test_guard_calls_report(self):
        profile = load_profile(MAP)
        records = []
        results = run_guard(
            profile,
            StaticSource(4000),
            interval=0.01,
            tolerance=5.0,
            max_rounds=2,
            echo=lambda *_a, **_k: None,
            report=records.append,
        )
        self.assertEqual(len(results), 2)
        self.assertEqual(len(records), 2)
        self.assertIn("expected", records[0])
        self.assertTrue(records[0]["ok"])
        self.assertEqual(records[1]["index"], 2)

    def test_stop_event_stops_loop(self):
        import threading

        profile = load_profile(MAP)
        stop = threading.Event()
        stop.set()
        results = run_guard(
            profile,
            StaticSource(4000),
            interval=0.01,
            max_rounds=5,
            echo=lambda *_a, **_k: None,
            stop_event=stop,
        )
        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
