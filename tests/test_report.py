import unittest

from report import summarize


class ReportTests(unittest.TestCase):
    def test_summary_counts_categories_without_printing_event_body(self):
        data = {
            "version": 1,
            "warningCount": 3,
            "complaintCreated": True,
            "events": [
                {"type": "owner_email", "at": "2026-01-01T00:00:00Z", "reasons": ["token"], "body": "private text"},
                {"type": "complaint", "at": "2026-01-01T00:00:00Z"},
            ],
        }
        report = summarize(data)
        self.assertIn("Blocked attempts: 3", report)
        self.assertIn("token: 1", report)
        self.assertNotIn("private text", report)

    def test_rejects_inconsistent_or_invalid_reports(self):
        cases = [
            {"version": 1, "warningCount": 3, "complaintCreated": False, "events": []},
            {"version": 1, "warningCount": True, "complaintCreated": False, "events": []},
            {"version": 1, "warningCount": 1, "complaintCreated": False, "events": [{"type": "owner_email", "at": "bad"}]},
            {"version": 1, "warningCount": 1, "complaintCreated": False, "events": [{"type": "owner_email", "at": "2026-01-01T00:00:00Z", "reasons": ["unknown"]}]},
        ]
        for data in cases:
            with self.subTest(data=data), self.assertRaises(ValueError):
                summarize(data)


if __name__ == "__main__":
    unittest.main()
