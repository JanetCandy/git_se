import unittest
from py_diff_guard import score_diff


class TestDiffGuard(unittest.TestCase):
    def test_low_risk(self):
        report = score_diff(["+print('hello')"])
        self.assertEqual(report.level, "LOW")

    def test_high_risk(self):
        report = score_diff(["+api_token = 'x'", "+ALTER TABLE users ADD COLUMN role TEXT"])
        self.assertEqual(report.level, "HIGH")
        self.assertIn("token", report.matched_tokens)


if __name__ == "__main__":
    unittest.main()