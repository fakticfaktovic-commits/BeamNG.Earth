import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("career", ROOT / "career.py")
career = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(career)


class CareerTests(unittest.TestCase):
    def test_xp_curve_is_unbounded_and_increasing(self):
        values = [career.xp_to_next(level) for level in (1, 10, 100, 1000)]
        self.assertEqual(values, sorted(values))
        self.assertGreater(values[-1], values[0])

    def test_delivery_rewards_scale_with_distance_and_quality(self):
        short = career.delivery_xp(40, 3, False, False)
        long = career.delivery_xp(400, 3, False, False)
        perfect = career.delivery_xp(400, 5, False, False)
        self.assertGreater(long, short)
        self.assertGreater(perfect, long)

    def test_damage_reduces_xp(self):
        clean = career.delivery_xp(120, 5, False, False)
        damaged = career.delivery_xp(120, 5, False, True)
        self.assertLess(damaged, clean)

    def test_payout_bonus_is_soft_capped(self):
        low = career.payout_progression_bonus(1)
        high = career.payout_progression_bonus(100000)
        self.assertEqual(low, 0)
        self.assertLess(high, 0.20)
        self.assertGreater(high, 0.199)


if __name__ == "__main__":
    unittest.main()
