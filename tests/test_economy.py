import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.economy import (  # noqa: E402
    EconomyLedger,
    MapProfile,
    MoneyValidator,
    extract_numbers,
    load_profile,
    quantize,
)

MAP = os.path.join(ROOT, "examples", "map_example.json")


class EconomyTest(unittest.TestCase):
    def setUp(self):
        self.profile = load_profile(MAP)

    def test_numbers_extracted(self):
        self.assertEqual(len(self.profile.numbers), 10)
        self.assertEqual(len(self.profile.used_numbers()), 10)
        self.assertEqual(self.profile.unused_numbers(), [])

    def test_numbers_extracted_from_nested(self):
        nums = extract_numbers({"a": {"b": [1, {"c": 2}]}, "flag": True, "name": "x"})
        values = sorted(n["value"] for n in nums)
        self.assertEqual(values, [1, 2])

    def test_income_rate(self):
        self.assertAlmostEqual(self.profile.income_rate, 3.2)

    def test_ledger_accrual_and_spend(self):
        ledger = EconomyLedger(self.profile, now=0.0)
        ledger.tick(1.0)
        self.assertAlmostEqual(ledger.credits, 4003.2)
        ledger.spend(500)
        self.assertAlmostEqual(ledger.credits, 3503.2)
        self.assertEqual(ledger.expected_display(), 3503.0)
        ledger.earn(100, "出售")
        self.assertAlmostEqual(ledger.credits, 3603.2)
        self.assertEqual(len(ledger.events), 2)

    def test_spend_rejects_negative(self):
        ledger = EconomyLedger(self.profile, now=0.0)
        with self.assertRaises(ValueError):
            ledger.spend(-1)

    def test_quantize(self):
        self.assertEqual(quantize(self.profile, 4001.6), 4002.0)
        self.assertEqual(quantize(self.profile, 4001.4), 4001.0)

    def test_validator_ok(self):
        ledger = EconomyLedger(self.profile, now=0.0)
        v = MoneyValidator(self.profile, ledger).check(ledger.expected_display())
        self.assertTrue(v.ok, v.reason)
        self.assertEqual(v.drift, 0.0)

    def test_validator_rejects_injection(self):
        ledger = EconomyLedger(self.profile, now=0.0)
        v = MoneyValidator(self.profile, ledger).check(4000 + 99999)
        self.assertFalse(v.ok)
        self.assertIn("异常入账", v.reason)

    def test_validator_rejects_negative(self):
        ledger = EconomyLedger(self.profile, now=0.0)
        v = MoneyValidator(self.profile, ledger).check(-1)
        self.assertFalse(v.ok)
        self.assertIn("负", v.reason)

    def test_validator_rejects_over_cap(self):
        ledger = EconomyLedger(self.profile, now=0.0)
        v = MoneyValidator(self.profile, ledger).check(self.profile.cap + 1)
        self.assertFalse(v.ok)
        self.assertIn("上限", v.reason)

    def test_ledger_caps_credits(self):
        ledger = EconomyLedger(self.profile, now=0.0)
        ledger.credits = 999998.0
        ledger.tick(1000.0)
        self.assertEqual(ledger.expected_display(), 999999.0)

    def test_tolerance_uses_dt_not_balance(self):
        raw = {
            "name": "t",
            "credit_type": "int",
            "tick_interval": 0.5,
            "start_credits": 200000,
            "cap": 999999,
            "income_sources": [{"rate_each": 1.0, "count": 1, "active": True}],
            "unit_costs": {},
        }
        profile = MapProfile(raw=raw)
        ledger = EconomyLedger(profile, now=0.0)
        validator = MoneyValidator(profile, ledger, tolerance_abs=5.0)
        # 余额二十万, 但固定容差只有 5: 加 300 必须拒绝
        self.assertFalse(validator.check(200300).ok)
        self.assertTrue(validator.check(200005).ok)
        # 过了一秒收入 1, 容差变成 6
        self.assertTrue(validator.check(200006, dt=1.0).ok)
        self.assertFalse(validator.check(200010, dt=1.0).ok)


if __name__ == "__main__":
    unittest.main()
