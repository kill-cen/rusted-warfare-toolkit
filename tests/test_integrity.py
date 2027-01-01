import hashlib
import json
import os
import shutil
import sys
import unittest
from itertools import count

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.integrity import (  # noqa: E402
    hash_region,
    load_baseline,
    save_baseline,
    verify_baseline,
)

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


class FakeMem:
    def __init__(self, blob, base=0x1000):
        self.blob = bytes(blob)
        self.base = base

    def read(self, addr, size):
        off = addr - self.base
        if off < 0 or off + size > len(self.blob):
            return None
        return self.blob[off : off + size]


class IntegrityTest(unittest.TestCase):
    def test_hash_region_matches_sha256(self):
        blob = b"hello world" * 100
        mem = FakeMem(blob)
        self.assertEqual(hash_region(mem, 0x1000, len(blob)), hashlib.sha256(blob).hexdigest())

    def test_hash_region_unreadable_does_not_raise(self):
        mem = FakeMem(b"")
        digest = hash_region(mem, 0x1000, 0x1000)
        self.assertEqual(len(digest), 64)

    def test_verify_detects_change(self):
        mem = FakeMem(b"abcd")
        baseline = {
            "modules": {
                "game.exe": {
                    "hash": hash_region(mem, 0x1000, 4),
                    "size": 4,
                    "base": 0x1000,
                }
            }
        }
        mods = [{"name": "game.exe", "base": 0x1000, "size": 4}]
        self.assertTrue(verify_baseline(mem, baseline, modules=mods)[0]["ok"])

        changed = FakeMem(b"abce")
        result = verify_baseline(changed, baseline, modules=mods)[0]
        self.assertFalse(result["ok"])
        self.assertIn("哈希", result["reason"])

        missing = verify_baseline(mem, baseline, modules=[{"name": "x.exe", "base": 0, "size": 1}])
        self.assertFalse(missing[0]["ok"])

    def test_baseline_roundtrip(self):
        d = workspace_tmpdir()
        try:
            path = os.path.join(d, "baseline.json")
            baseline = {"created": "t", "modules": {"a.exe": {"hash": "x", "size": 1, "base": 0}}}
            save_baseline(path, baseline)
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            self.assertEqual(raw["modules"]["a.exe"]["hash"], "x")
            self.assertEqual(load_baseline(path), baseline)
        finally:
            cleanup(d)


if __name__ == "__main__":
    unittest.main()
