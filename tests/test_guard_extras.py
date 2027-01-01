import json
import os
import shutil
import sys
import unittest
from itertools import count

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.adapters import CreditSource, FileSource  # noqa: E402
from rwkit.economy import load_profile  # noqa: E402
from rwkit.events import EventFeed  # noqa: E402
from rwkit.guard import run_guard  # noqa: E402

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


def quiet(*_args, **_kwargs):
    return None


class StaticSource(CreditSource):
    def __init__(self, value):
        self.value = value

    def read(self):
        return self.value


class FlakySource(CreditSource):
    def __init__(self, value):
        self.value = value
        self.calls = 0

    def read(self):
        self.calls += 1
        if self.calls == 1:
            raise OSError("boom")
        return self.value


class EventFeedTest(unittest.TestCase):
    def test_poll_only_new_lines(self):
        d = workspace_tmpdir()
        try:
            path = os.path.join(d, "events.jsonl")
            with open(path, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "spend", "amount": 500, "reason": "建造者"}) + "\n")
            feed = EventFeed(path)
            first = feed.poll()
            self.assertEqual(len(first), 1)
            self.assertEqual(first[0]["amount"], 500)
            self.assertEqual(feed.poll(), [])

            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"type": "earn", "amount": 50}) + "\n")
            second = feed.poll()
            self.assertEqual(len(second), 1)
            self.assertEqual(second[0]["type"], "earn")
        finally:
            cleanup(d)

    def test_partial_line_waits(self):
        d = workspace_tmpdir()
        try:
            path = os.path.join(d, "events.jsonl")
            with open(path, "w", encoding="utf-8") as f:
                f.write('{"type": "spend", "amount": 5')
            feed = EventFeed(path)
            self.assertEqual(feed.poll(), [])
            with open(path, "a", encoding="utf-8") as f:
                f.write('00}\n')
            events = feed.poll()
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["amount"], 500)
        finally:
            cleanup(d)


class GuardExtrasTest(unittest.TestCase):
    def test_events_are_applied(self):
        profile = load_profile(MAP)
        d = workspace_tmpdir()
        try:
            feed_path = os.path.join(d, "credits.json")
            ev_path = os.path.join(d, "events.jsonl")
            with open(feed_path, "w", encoding="utf-8") as f:
                json.dump({"credits": 3500}, f)
            with open(ev_path, "w", encoding="utf-8") as f:
                f.write(json.dumps({"type": "spend", "amount": 500}) + "\n")
            results = run_guard(
                profile,
                FileSource(feed_path),
                interval=0.01,
                tolerance=5.0,
                events=EventFeed(ev_path),
                max_rounds=1,
                echo=quiet,
            )
            self.assertEqual(len(results), 1)
            self.assertTrue(results[0].verdict.ok, results[0].verdict.reason)
            self.assertEqual(results[0].verdict.expected, 3500.0)
        finally:
            cleanup(d)

    def test_fix_waits_for_confidence(self):
        profile = load_profile(MAP)
        d = workspace_tmpdir()
        try:
            path = os.path.join(d, "credits.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"credits": 123456}, f)
            results = run_guard(
                profile,
                FileSource(path),
                interval=0.01,
                tolerance=5.0,
                fix=True,
                fix_after=2,
                max_rounds=2,
                echo=quiet,
            )
            self.assertEqual(len(results), 2)
            self.assertFalse(results[0].corrected)
            self.assertTrue(results[1].corrected)
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertTrue(data.get("corrected"))
        finally:
            cleanup(d)

    def test_read_error_does_not_break_loop(self):
        profile = load_profile(MAP)
        results = run_guard(
            profile,
            FlakySource(4000),
            interval=0.01,
            tolerance=5.0,
            max_rounds=2,
            echo=quiet,
        )
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0].verdict.ok)

    def test_frozen_clock_no_drift(self):
        profile = load_profile(MAP)
        now = [100.0]
        results = run_guard(
            profile,
            StaticSource(4000),
            interval=0.5,
            tolerance=5.0,
            max_rounds=3,
            echo=quiet,
            clock=lambda: now[0],
            sleep=lambda dt: None,
        )
        self.assertEqual(len(results), 3)
        self.assertTrue(all(r.verdict.ok for r in results))

    def test_file_write_is_atomic(self):
        d = workspace_tmpdir()
        try:
            path = os.path.join(d, "credits.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"credits": 4000}, f)
            source = FileSource(path)
            self.assertTrue(source.write(3999.5))
            self.assertFalse(os.path.exists(path + ".tmp"))
            self.assertEqual(source.read(), 3999.5)
        finally:
            cleanup(d)


if __name__ == "__main__":
    unittest.main()
