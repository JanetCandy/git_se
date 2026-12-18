import os
import tempfile
import unittest

import scanner


class TestDiffRiskScanner(unittest.TestCase):
    def test_detect_secret_and_eval(self):
        diff = """diff --git a/config.py b/config.py
--- a/config.py
+++ b/config.py
+api_key = "sk-test-1234567890abcdef"
+eval("1+1")
"""
        report = scanner.scan_diff_text(diff)
        self.assertEqual(report["level"], "HIGH")
        self.assertGreaterEqual(report["risk_score"], 60)
        ids = {f["rule_id"] for f in report["findings"]}
        self.assertIn("SECRET_KEY", ids)
        self.assertIn("DANGEROUS_EXEC", ids)

    def test_clean_diff_and_save_audit(self):
        diff = """diff --git a/math_util.py b/math_util.py
+++ b/math_util.py
+def add(a, b):
+    return a + b
"""
        report = scanner.scan_diff_text(diff)
        self.assertEqual(report["level"], "LOW")
        self.assertEqual(report["risk_score"], 0)

        with tempfile.TemporaryDirectory() as tmp:
            db = os.path.join(tmp, "audit.db")
            row_id = scanner.save_audit("unit-test", report, db_path=db)
            self.assertGreater(row_id, 0)


if __name__ == "__main__":
    unittest.main()