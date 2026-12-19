"""Unit tests for SystemDoctorService and CLI report formatting."""

import json
import subprocess
import sys
import unittest

from app.services.system_doctor import DoctorCheckStatus, SystemDoctorService


class TestSystemDoctor(unittest.TestCase):
    def test_run_all_returns_expected_checks(self) -> None:
        report = SystemDoctorService().run_all()
        names = {c.name for c in report.checks}
        expected = {
            "python_runtime",
            "user_data_paths",
            "sqlite_wal_health",
            "browser_binary",
            "stale_profile_locks",
            "ssl_certificates",
        }
        self.assertEqual(names, expected)
        self.assertIn(report.overall_status, (DoctorCheckStatus.PASS, DoctorCheckStatus.WARN, DoctorCheckStatus.FAIL))

    def test_report_serializes_cleanly(self) -> None:
        report = SystemDoctorService().run_all()
        payload = report.to_dict()
        self.assertEqual(payload["product"], "JobPilot by Fayvion AI")
        self.assertEqual(len(payload["checks"]), 6)
        text_output = report.format_text()
        self.assertIn("System Doctor", text_output)
        self.assertIn("python_runtime", text_output)

    def test_cli_doctor_json_flag(self) -> None:
        proc = subprocess.run(
            [sys.executable, "run_desktop.py", "--doctor", "--json"],
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertIn(proc.returncode, (0, 1))
        data = json.loads(proc.stdout)
        self.assertIn("overall_status", data)
        self.assertIn("checks", data)


if __name__ == "__main__":
    unittest.main()
