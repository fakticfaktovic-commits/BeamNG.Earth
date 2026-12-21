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
        self.assertLess(career.delivery_xp(120, 5, False, True),
                        career.delivery_xp(120, 5, False, False))

    def test_payout_bonus_interpolates_between_level_milestones(self):
        self.assertEqual(career.payout_progression_bonus(1), 0)
        self.assertAlmostEqual(career.payout_progression_bonus(10), 0.20)
        self.assertAlmostEqual(career.payout_progression_bonus(25), 0.35)
        self.assertAlmostEqual(career.payout_progression_bonus(50), 0.50)
        self.assertAlmostEqual(career.payout_progression_bonus(100), 0.80)
        self.assertAlmostEqual(career.payout_progression_bonus(200), 1.10)
        self.assertAlmostEqual(career.payout_progression_bonus(300), 1.40)

    def test_payout_bonus_caps_at_two_hundred_percent(self):
        self.assertAlmostEqual(career.payout_progression_bonus(600), 2.00)
        self.assertAlmostEqual(career.payout_progression_bonus(100000), 2.00)
        with self.assertRaises(ValueError):
            career.payout_progression_bonus(0)

    def test_business_income_rewards_distance_quality_and_dispatch(self):
        short = career.business_income(40, 3, False, False)
        long = career.business_income(400, 3, False, False)
        self.assertGreater(long, short)
        self.assertGreater(career.business_income(400, 5, False, False), long)
        self.assertGreater(career.business_income(400, 3, True, False), long)

    def test_damage_reduces_business_income(self):
        self.assertLess(career.business_income(120, 5, False, True),
                        career.business_income(120, 5, False, False))

    def test_fleet_purchase(self):
        data = career.new_career()
        self.assertEqual(career.fleet_purchase_cost(1, 2), 7500)
        with self.assertRaises(ValueError):
            career.buy_vehicles(data, 1)
        data["business_funds"] = 2500
        self.assertEqual(career.buy_vehicles(data, 1), 2500)
        self.assertEqual(data["fleet_vehicles"], 2)

    def test_company_name_validation(self):
        data = career.new_career()
        career.rename_company(data, "  Northern   Star  ")
        self.assertEqual(data["company_name"], "Northern Star")
        for invalid in ("", " " * 3, "x" * 49):
            with self.assertRaises(ValueError):
                career.rename_company(data, invalid)

    def test_branch_purchase_and_duplicate_protection(self):
        data = career.new_career()
        data["business_funds"] = 8000
        self.assertEqual(career.open_branch(data, "Vilnius Hub", "Baltics"), 8000)
        self.assertEqual(data["business_funds"], 0)
        with self.assertRaises(ValueError):
            career.open_branch(data, "vilnius hub", "Lithuania")
        self.assertEqual(career.branch_open_cost(1), 11000)

    def test_driver_hiring_and_duplicate_protection(self):
        data = career.new_career()
        data["business_funds"] = 5000
        self.assertEqual(career.hire_driver(data, "Alex"), 5000)
        self.assertEqual(data["drivers"][0], {"name": "Alex", "skill": 1,
                                              "experience_weeks": 0, "specialty": "balanced"})
        self.assertEqual(len(data["drivers"]), 1)
        with self.assertRaises(ValueError):
            career.hire_driver(data, " alex ")
        self.assertEqual(career.driver_hire_cost(1), 7500)

    def test_driver_skill_changes_salary_revenue_and_hiring_cost(self):
        self.assertEqual(career.driver_weekly_revenue(1), 850)
        self.assertEqual(career.driver_weekly_revenue(5), 1450)
        self.assertEqual(career.driver_weekly_salary(1), 400)
        self.assertEqual(career.driver_weekly_salary(5), 800)
        data = career.new_career()
        data["business_funds"] = 10000
        self.assertEqual(career.hire_driver(data, "Expert", 5), 9000)
        self.assertEqual(data["drivers"], [{"name": "Expert", "skill": 5, "experience_weeks": 0,
                                            "specialty": "balanced"}])
        for invalid in (0, 6):
            with self.assertRaises(ValueError):
                career.hire_driver(data, "Invalid", invalid)
            with self.assertRaises(ValueError):
                career.driver_weekly_salary(invalid)

    def test_drivers_gain_skill_after_ten_operating_weeks(self):
        data = career.new_career()
        data["drivers"] = [{"name": "Alex", "skill": 1, "experience_weeks": 0}]
        report = career.close_business_week(data, 9)
        self.assertEqual(report["promotions"], [])
        self.assertEqual(data["drivers"][0]["skill"], 1)
        self.assertEqual(data["drivers"][0]["experience_weeks"], 9)
        report = career.close_business_week(data, 1)
        self.assertEqual(report["promotions"], [{"name": "Alex", "skill": 2}])
        self.assertEqual(data["drivers"][0]["skill"], 2)
        self.assertEqual(data["drivers"][0]["experience_weeks"], 0)

    def test_driver_specialties_change_company_economics(self):
        self.assertGreater(career.driver_weekly_revenue(3, "careful"),
                           career.driver_weekly_revenue(3, "balanced"))
        self.assertLess(career.driver_weekly_salary(3, "efficient"),
                        career.driver_weekly_salary(3, "balanced"))
        self.assertGreater(career.driver_weekly_revenue(3, "express"),
                           career.driver_weekly_revenue(3, "careful"))
        data = career.new_career()
        data["business_funds"] = 7000
        career.hire_driver(data, "Racer", 3, "express")
        report = career.close_business_week(data)
        self.assertEqual(report["driver_revenue"], 1322)
        self.assertEqual(report["driver_wages"], 672)
        with self.assertRaises(ValueError):
            career.driver_weekly_revenue(3, "unknown")

    def test_driver_skill_caps_at_five(self):
        data = career.new_career()
        data["drivers"] = [{"name": "Expert", "skill": 5, "experience_weeks": 9}]
        report = career.close_business_week(data, 3)
        self.assertEqual(report["promotions"], [])
        self.assertEqual(data["drivers"][0]["skill"], 5)

    def test_only_drivers_with_available_fleet_vehicles_operate(self):
        data = career.new_career()
        data["business_funds"] = 0
        data["drivers"] = [
            {"name": "Alex", "skill": 1, "experience_weeks": 9},
            {"name": "Sam", "skill": 3, "experience_weeks": 0},
        ]
        report = career.close_business_week(data)
        self.assertEqual(report["active_drivers"], 1)
        self.assertEqual(report["idle_drivers"], 1)
        self.assertEqual(report["driver_revenue"], 850)
        self.assertEqual(report["driver_wages"], 400)
        self.assertEqual(report["promotions"], [{"name": "Alex", "skill": 2}])
        self.assertEqual(data["drivers"][1]["experience_weeks"], 0)

    def test_weekly_company_finances(self):
        data = career.new_career()
        data["drivers"] = [{"name": "Alex", "skill": 1}, {"name": "Sam", "skill": 3}]
        data["fleet_vehicles"] = 2
        data["branches"] = [{"name": "Hub", "region": "North"}]
        report = career.close_business_week(data, 2)
        self.assertEqual(report, {"weeks": 2, "revenue": 5000,
                                  "expenses": 2800, "net": 2200,
                                  "driver_revenue": 4000, "driver_wages": 2000,
                                  "branch_revenue": 1000, "branch_costs": 500,
                                  "fleet_maintenance": 300, "active_drivers": 2,
                                  "idle_drivers": 0, "promotions": []})
        self.assertEqual(data["business_funds"], 2200)
        self.assertEqual(data["weeks_operated"], 2)
        with self.assertRaises(ValueError):
            career.close_business_week(data, 0)

    def test_fleet_maintenance_scales_with_vehicle_count_and_weeks(self):
        data = career.new_career()
        data["fleet_vehicles"] = 4
        report = career.close_business_week(data, 3)
        self.assertEqual(report["fleet_maintenance"], 900)
        self.assertEqual(report["expenses"], 900)
        self.assertEqual(report["net"], -900)
        self.assertEqual(data["business_funds"], -900)

    def test_negative_or_nonfinite_distance_is_rejected(self):
        for distance in (-1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                career.delivery_xp(distance, 5, False, False)
            with self.assertRaises(ValueError):
                career.business_income(distance, 5, False, False)


if __name__ == "__main__":
    unittest.main()
