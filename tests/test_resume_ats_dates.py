"""Unit tests for ATS non-ASCII date range detection in ResumeParserService."""

import unittest

from app.services.resume_parser import ResumeParserService


class TestResumeAtsDates(unittest.TestCase):
    """Tests Workday/ATS non-ASCII date range detection without false positives."""

    def test_ascii_date_range_passes(self):
        text = "Senior Engineer, Acme Corp (2020 - 2024)\nBuilt distributed services."
        hits = ResumeParserService.find_non_ascii_date_ranges(text)
        self.assertEqual(hits, [])

    def test_en_dash_date_range_detected(self):
        text = "Senior Engineer, Acme Corp (2020 \u2013 2024)\nBuilt distributed services."
        hits = ResumeParserService.find_non_ascii_date_ranges(text)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][1], "\u2013")

    def test_em_dash_with_present_detected(self):
        text = "Lead Developer, Beta Inc (2021\u2014Present)"
        hits = ResumeParserService.find_non_ascii_date_ranges(text)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0][1], "\u2014")

    def test_quantity_and_currency_ranges_ignored(self):
        text = "Handled $1500\u20132000 monthly budget and 2000\u20135000 requests/s."
        hits = ResumeParserService.find_non_ascii_date_ranges(text)
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
