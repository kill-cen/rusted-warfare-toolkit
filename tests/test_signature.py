import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.signature import parse_pattern, scan_bytes  # noqa: E402


class SignatureTest(unittest.TestCase):
    def test_parse_wildcards(self):
        data, mask = parse_pattern("48 8B ?? 05")
        self.assertEqual(data, b"\x48\x8b\x00\x05")
        self.assertEqual(mask, b"\x01\x01\x00\x01")

    def test_parse_comma_and_0x(self):
        data, mask = parse_pattern("0x48,0x8b,0x5")
        self.assertEqual(data, b"\x48\x8b\x05")
        self.assertEqual(mask, b"\x01\x01\x01")

    def test_parse_bad(self):
        with self.assertRaises(ValueError):
            parse_pattern("48 zz")
        with self.assertRaises(ValueError):
            parse_pattern("")

    def test_scan_bytes_wildcard(self):
        data = b"\x90\x48\x8b\x05\x11\x22\x33\x44\x90"
        pat, mask = parse_pattern("48 8B 05 ?? ?? ?? ??")
        self.assertEqual(scan_bytes(data, pat, mask), [1])

    def test_scan_bytes_multiple(self):
        data = b"\xaa\xbb\x00\xaa\xbb\x01\xaa\xbb\x02"
        pat, mask = parse_pattern("AA BB ??")
        self.assertEqual(scan_bytes(data, pat, mask), [0, 3, 6])

    def test_scan_bytes_no_match(self):
        pat, mask = parse_pattern("11 22 33")
        self.assertEqual(scan_bytes(b"\x00\x01", pat, mask), [])


if __name__ == "__main__":
    unittest.main()
