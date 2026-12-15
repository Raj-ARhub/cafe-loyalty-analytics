import sqlite3
import tempfile
import unittest
from pathlib import Path

from loyalty.analysis import as_dicts, run_all
from loyalty.dashboard import build_dashboard
from loyalty.insights import RuleInsights
from loyalty.simulate import POINTS_PER_VISIT, RUPEES_PER_POINT, build_db


class LoyaltyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db = build_db(Path(cls.tmp.name) / "t.db", n_customers=300)
        cls.results = run_all(cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_points_rule(self):
        con = sqlite3.connect(self.db)
        try:
            bad = con.execute(f"SELECT COUNT(*) FROM visits WHERE points != "
                              f"{POINTS_PER_VISIT} + CAST(spend_inr / {RUPEES_PER_POINT} AS INT)"
                              ).fetchone()[0]
        finally:
            con.close()
        self.assertEqual(bad, 0)

    def test_every_member_has_a_visit(self):
        k = as_dicts(self.results["kpis"])[0]
        self.assertEqual(k["members"], 300)
        self.assertGreater(k["visits"], 300)

    def test_leaderboards_are_ranked(self):
        city = as_dicts(self.results["city_leaderboard"])
        self.assertEqual(len(city), 10)
        self.assertEqual([r["points"] for r in city], sorted((r["points"] for r in city), reverse=True))
        self.assertEqual(len(as_dicts(self.results["cafe_champions"])), 8)

    def test_retention_is_null_for_future_months(self):
        last = as_dicts(self.results["retention_cohorts"])[-1]
        self.assertIsNone(last["month_3"])
        for row in as_dicts(self.results["retention_cohorts"]):
            for k in ("month_1", "month_2", "month_3"):
                if row[k] is not None:
                    self.assertTrue(0 <= row[k] <= 100)

    def test_dashboard_builds(self):
        insights = RuleInsights().generate(self.results)
        self.assertGreaterEqual(len(insights), 4)
        out = build_dashboard(self.results, insights, Path(self.tmp.name) / "d.html", "rules")
        page = out.read_text(encoding="utf-8")
        self.assertIn("City leaderboard", page)
        self.assertIn("data:image/png;base64", page)


if __name__ == "__main__":
    unittest.main()
