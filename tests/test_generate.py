import unittest
from datetime import date
from unittest.mock import patch

import generate


class CalendarTests(unittest.TestCase):
    def test_in_lieu_display_preserves_source_identity(self):
        import hashlib
        records = [(date(2026, 8, 10), "National Day (Observed)"), (date(2026, 12, 25), "Christmas Day")]
        calendar = generate.render_calendar(records, "20261213T000000Z")
        self.assertIn("SUMMARY:National Day (In Lieu)", calendar)
        self.assertIn("SUMMARY:Christmas Day", calendar)
        self.assertNotIn("SUMMARY:National Day (Observed)", calendar)
        uid = hashlib.sha256(b"2026:National Day (Observed):1").hexdigest()[:24]
        self.assertIn("UID:" + uid + "@sg-public-holidays.cpfan.github.io", calendar)
        self.assertEqual(records[0][1], "National Day (Observed)")

    def test_rolling_window_advances_at_new_year(self):
        records = [(date(year, 1, 1), "New Year's Day") for year in range(2024, 2029)]
        self.assertEqual([day.year for day, _ in generate.rolling_window(records, 2026)], [2025, 2026, 2027])
        self.assertEqual([day.year for day, _ in generate.rolling_window(records, 2027)], [2026, 2027, 2028])

    def test_rolling_window_does_not_predict_unpublished_holidays(self):
        records = [(date(2026, 1, 1), "New Year's Day"), (date(2027, 1, 1), "New Year's Day")]
        self.assertEqual(generate.rolling_window(records, 2027), records)

    def test_rolling_window_rejects_missing_current_year(self):
        with self.assertRaises(ValueError):
            generate.rolling_window([(date(2026, 1, 1), "New Year's Day")], 2027)

    def test_rejects_incomplete_data(self):
        with self.assertRaises(ValueError):
            generate.normalise_records([{"date": "2027-03-10", "holiday": "Hari Raya Puasa"}])

    def test_event_identifier_survives_date_change(self):
        before = generate.render_calendar([(date(2027, 3, 10), "Hari Raya Puasa")], "20261213T000000Z")
        after = generate.render_calendar([(date(2027, 3, 11), "Hari Raya Puasa")], "20261213T000000Z")
        uid = lambda value: next(line for line in value.splitlines() if line.startswith("UID:"))
        self.assertEqual(uid(before), uid(after))
        self.assertIn("DTSTART;VALUE=DATE:20270311", after)

    def test_escaping_and_folding(self):
        self.assertEqual(generate.escape_text("A,B;C\\D\nE"), "A\\,B\\;C\\\\D\\nE")
        text = generate.fold_line("SUMMARY:" + "华" * 50)
        self.assertTrue(all(len(line.encode("utf-8")) <= 75 for line in text.split("\r\n")))

    def test_multiple_chinese_new_year_days_have_distinct_ids(self):
        records = [(date(2027, 2, 6), "Chinese New Year"), (date(2027, 2, 7), "Chinese New Year")]
        calendar = generate.render_calendar(records, "20261213T000000Z")
        uids = [line for line in calendar.splitlines() if line.startswith("UID:")]
        self.assertEqual(len(uids), 2)
        self.assertNotEqual(*uids)

    def test_total_requires_complete_single_page(self):
        class FakeResponse:
            def __enter__(self): return self
            def __exit__(self, *args): return False
        with patch.object(generate, "urlopen", return_value=FakeResponse()), patch.object(
            generate.json, "load", return_value={"success": True, "result": {"total": 105, "records": [{}]}}
        ):
            with self.assertRaisesRegex(ValueError, "Incomplete dataset"):
                generate.fetch_records()


if __name__ == "__main__":
    unittest.main()
