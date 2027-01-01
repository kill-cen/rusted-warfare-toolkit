import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

if sys.platform == "win32":
    from rwkit.memory import memory_selftest


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class MemoryTest(unittest.TestCase):
    def test_selftest_scan_and_write(self):
        self.assertTrue(memory_selftest(verbose=False))

    def test_find_pattern_in_buffer(self):
        import ctypes

        from rwkit.memory import Memory

        buf = (ctypes.c_ubyte * 16)(
            0x90, 0x48, 0x8B, 0x05, 0x11, 0x22, 0x33, 0x44,
            0, 0, 0, 0, 0, 0, 0, 0,
        )
        mem = Memory(0, self_handle=True)
        try:
            hits = mem.find_pattern(
                "48 8B 05 ?? ?? ?? ??", start=ctypes.addressof(buf), size=16
            )
        finally:
            mem.close()
        self.assertIn(ctypes.addressof(buf) + 1, hits)


if __name__ == "__main__":
    unittest.main()
