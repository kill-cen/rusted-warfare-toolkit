import os
import shutil
import struct
import sys
import unittest
from itertools import count

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.snapshot import (  # noqa: E402
    capture,
    diff,
    digest,
    load_snapshot,
    parse_field,
    save_snapshot,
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
    def __init__(self, blobs):
        self.blobs = blobs

    def read(self, addr, size):
        blob = self.blobs.get(addr)
        if blob is None or len(blob) < size:
            return None
        return blob[:size]


class SnapshotTest(unittest.TestCase):
    def test_parse_field(self):
        f = parse_field("金钱=0x100:int")
        self.assertEqual(f, {"name": "金钱", "addr": 0x100, "kind": "int"})
        f2 = parse_field("rates = 0x200 : float")
        self.assertEqual(f2["kind"], "float")
        with self.assertRaises(ValueError):
            parse_field("无等号")
        with self.assertRaises(ValueError):
            parse_field("a=0x100:double")

    def test_capture_and_diff(self):
        mem = FakeMem({0x100: struct.pack("<I", 1234), 0x200: struct.pack("<f", 1.5)})
        fields = [
            {"name": "money", "addr": 0x100, "kind": "int"},
            {"name": "rate", "addr": 0x200, "kind": "float"},
            {"name": "gone", "addr": 0x300, "kind": "int"},
        ]
        before = capture(mem, fields)
        self.assertEqual(before["money"], 1234)
        self.assertAlmostEqual(before["rate"], 1.5)
        self.assertIsNone(before["gone"])

        mem2 = FakeMem({0x100: struct.pack("<I", 9999), 0x200: struct.pack("<f", 1.5)})
        after = capture(mem2, fields)
        changes = diff(before, after)
        self.assertEqual(list(changes.keys()), ["money"])
        self.assertEqual(changes["money"], (1234, 9999))

    def test_digest_stable(self):
        self.assertEqual(digest({"a": 1, "b": 2}), digest({"b": 2, "a": 1}))
        self.assertNotEqual(digest({"a": 1}), digest({"a": 2}))

    def test_save_load_snapshot(self):
        d = workspace_tmpdir()
        try:
            path = os.path.join(d, "snap.json")
            save_snapshot(path, {"money": 1234})
            record = load_snapshot(path)
            self.assertEqual(record["values"], {"money": 1234})
            self.assertEqual(record["digest"], digest({"money": 1234}))
        finally:
            cleanup(d)


if __name__ == "__main__":
    unittest.main()
