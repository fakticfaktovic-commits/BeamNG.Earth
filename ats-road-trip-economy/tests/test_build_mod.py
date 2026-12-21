import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("build_mod", ROOT / "tools/build_mod.py")
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


class BuildModTests(unittest.TestCase):
    def test_only_explicit_key_is_changed_and_comment_is_kept(self):
        source = "SiiNunit {\\n car_quick_job_reward: 100 # base\\n truck_reward: 500\\n}\\n"
        result, changes = builder.patch_sii(source, {"car_quick_job_reward": 1.25})
        self.assertIn("car_quick_job_reward: 125 # base", result)
        self.assertIn("truck_reward: 500", result)
        self.assertEqual(changes["car_quick_job_reward"], (100.0, 125.0))

    def test_missing_key_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "not found"):
            builder.patch_sii("SiiNunit { }", {"not_a_real_key": 1.2})

    def test_duplicate_key_fails_closed(self):
        source = "SiiNunit {\\n rate: 1\\n rate: 2\\n}"
        with self.assertRaisesRegex(ValueError, "more than once"):
            builder.patch_sii(source, {"rate": 1.2})

    def test_invalid_non_sii_input_fails(self):
        with self.assertRaisesRegex(ValueError, "SII"):
            builder.patch_sii("not a definition", {})


if __name__ == "__main__":
    unittest.main()
