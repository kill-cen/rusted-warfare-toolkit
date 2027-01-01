import json
import os
import shutil
import sys
import unittest
from itertools import count

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.adapters import FileSource  # noqa: E402
from rwkit.demo import run_demo  # noqa: E402
from rwkit.economy import load_profile  # noqa: E402
from rwkit.guard import run_guard  # noqa: E402

MAP = os.path.join(ROOT, "examples", "map_example.json")


_counter = count(1)


def workspace_tmpdir():
    """测试用临时目录, 放在仓库里。

    不用 tempfile.mkdtemp: 它会套上 0700 ACL, 在某些受限环境里写不进去。
    """
    base = os.path.join(ROOT, ".tmp_tests")
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, "case_%d_%d" % (os.getpid(), next(_counter)))
    os.makedirs(path, exist_ok=True)
    return path

def cleanup(path):
    shutil.rmtree(path, ignore_errors=True)
    base = os.path.dirname(path)
    try:
        os.rmdir(base)
    except OSError:
        pass


class FakeClock:
    def __init__(self, start=100.0):
        self.t = float(start)

    def __call__(self):
        return self.t


class DemoTest(unittest.TestCase):
    def test_demo_rejects_once_and_corrects(self):
        profile = load_profile(MAP)
        clock = FakeClock()
        slept = []

        def sleep(dt):
            slept.append(dt)
            clock.t += dt

        rejects = run_demo(
            profile,
            interval=0.5,
            rounds=8,
            tolerance=5.0,
            echo=lambda *_a, **_k: None,
            clock=clock,
            sleep=sleep,
        )
        self.assertEqual(rejects, 1)
        self.assertEqual(len(slept), 8)


class FileSourceTest(unittest.TestCase):
    def test_round_trip(self):
        d = workspace_tmpdir()
        try:
            path = os.path.join(d, "credits.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"credits": 4000}, f)
            source = FileSource(path)
            self.assertEqual(source.read(), 4000.0)
            self.assertTrue(source.write(3999.5))
            self.assertEqual(source.read(), 3999.5)
        finally:
            cleanup(d)

    def test_guard_rejects_and_fixes_feed(self):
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
                max_rounds=1,
                echo=lambda *_a, **_k: None,
            )
            self.assertEqual(len(results), 1)
            self.assertFalse(results[0].verdict.ok)
            self.assertTrue(results[0].corrected)
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.assertTrue(data.get("corrected"))
            self.assertAlmostEqual(data["credits"], results[0].verdict.expected)
        finally:
            cleanup(d)


if __name__ == "__main__":
    unittest.main()
