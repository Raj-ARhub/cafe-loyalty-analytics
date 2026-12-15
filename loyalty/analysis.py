"""SQL analyses for the loyalty programme. Every metric is a plain SQL query you can read."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from .simulate import DEFAULT_DB

QUERIES = {
    "kpis": """
        WITH per_customer AS (SELECT customer_id, COUNT(*) AS visits FROM visits GROUP BY customer_id)
        SELECT
          (SELECT COUNT(*) FROM customers)                                   AS members,
          (SELECT COUNT(*) FROM visits)                                      AS visits,
          (SELECT ROUND(SUM(spend_inr)) FROM visits)                         AS revenue_inr,
          (SELECT ROUND(AVG(spend_inr)) FROM visits)                         AS avg_ticket_inr,
          ROUND(100.0 * SUM(visits >= 2) / COUNT(*), 1)                      AS repeat_rate_pct,
          ROUND(AVG(visits), 2)                                              AS visits_per_member,
          (SELECT ROUND(100.0 * COUNT(DISTINCT customer_id) /
                  (SELECT COUNT(*) FROM customers), 1) FROM redemptions)     AS redeemer_pct
        FROM per_customer""",

    # Cafe leaderboard: which partner cafes drive the most loyal traffic.
    "cafe_leaderboard": """
        WITH cafe_customers AS (
          SELECT cafe_id, customer_id, COUNT(*) AS n FROM visits GROUP BY cafe_id, customer_id)
        SELECT c.name AS cafe, c.area,
               SUM(cc.n)                                        AS visits,
               COUNT(*)                                         AS unique_customers,
               ROUND(100.0 * SUM(cc.n >= 3) / COUNT(*), 1)      AS loyal_pct,
               (SELECT ROUND(SUM(spend_inr)) FROM visits v WHERE v.cafe_id = c.cafe_id) AS revenue_inr,
               RANK() OVER (ORDER BY SUM(cc.n) DESC)            AS rank
        FROM cafe_customers cc JOIN cafes c ON c.cafe_id = cc.cafe_id
        GROUP BY c.cafe_id ORDER BY rank""",

    # City-wide customer leaderboard by points earned (what users see in the app).
    "city_leaderboard": """
        SELECT RANK() OVER (ORDER BY SUM(v.points) DESC) AS rank,
               cu.username, COUNT(*) AS visits, SUM(v.points) AS points,
               COUNT(DISTINCT v.cafe_id) AS cafes_visited
        FROM visits v JOIN customers cu ON cu.customer_id = v.customer_id
        GROUP BY cu.customer_id ORDER BY points DESC LIMIT 10""",

    # Per-cafe leaderboard: the #1 regular at each cafe (window function per partition).
    "cafe_champions": """
        WITH scores AS (
          SELECT v.cafe_id, v.customer_id, SUM(v.points) AS points,
                 ROW_NUMBER() OVER (PARTITION BY v.cafe_id ORDER BY SUM(v.points) DESC,
                                    v.customer_id) AS rn
          FROM visits v GROUP BY v.cafe_id, v.customer_id)
        SELECT c.name AS cafe, cu.username AS champion, s.points
        FROM scores s JOIN cafes c ON c.cafe_id = s.cafe_id
        JOIN customers cu ON cu.customer_id = s.customer_id
        WHERE s.rn = 1 ORDER BY s.points DESC""",

    "monthly_trend": """
        SELECT strftime('%Y-%m', visited_at) AS month, COUNT(*) AS visits,
               COUNT(DISTINCT customer_id) AS active_members, ROUND(SUM(spend_inr)) AS revenue_inr
        FROM visits GROUP BY month ORDER BY month""",

    # Cohort retention: % of each signup-month cohort still visiting N months later.
    # Months that have not happened yet for a cohort are NULL, not 0%.
    "retention_cohorts": """
        WITH month_idx AS (
          SELECT customer_id,
                 CAST(strftime('%Y', visited_at) AS INT) * 12
                   + CAST(strftime('%m', visited_at) AS INT) AS m
          FROM visits),
        first_month AS (SELECT customer_id, MIN(m) AS cohort_m FROM month_idx GROUP BY customer_id),
        activity AS (
          SELECT DISTINCT mi.customer_id, f.cohort_m, mi.m - f.cohort_m AS month_offset
          FROM month_idx mi JOIN first_month f ON f.customer_id = mi.customer_id),
        last AS (SELECT MAX(m) AS last_m FROM month_idx)
        SELECT printf('%04d-%02d', (cohort_m - 1) / 12, (cohort_m - 1) % 12 + 1) AS cohort,
               COUNT(DISTINCT CASE WHEN month_offset = 0 THEN customer_id END) AS cohort_size,
               CASE WHEN cohort_m + 1 <= (SELECT last_m FROM last) THEN
                 ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_offset = 1 THEN customer_id END) /
                       COUNT(DISTINCT CASE WHEN month_offset = 0 THEN customer_id END), 1) END AS month_1,
               CASE WHEN cohort_m + 2 <= (SELECT last_m FROM last) THEN
                 ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_offset = 2 THEN customer_id END) /
                       COUNT(DISTINCT CASE WHEN month_offset = 0 THEN customer_id END), 1) END AS month_2,
               CASE WHEN cohort_m + 3 <= (SELECT last_m FROM last) THEN
                 ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_offset = 3 THEN customer_id END) /
                       COUNT(DISTINCT CASE WHEN month_offset = 0 THEN customer_id END), 1) END AS month_3
        FROM activity GROUP BY cohort_m ORDER BY cohort_m""",

    "rewards": """
        SELECT r.name AS reward, r.points_cost, COUNT(rd.redemption_id) AS redemptions
        FROM rewards r LEFT JOIN redemptions rd ON rd.reward_id = r.reward_id
        GROUP BY r.reward_id ORDER BY redemptions DESC""",

    "redeemers_vs_not": """
        WITH per_customer AS (
          SELECT v.customer_id, COUNT(*) AS visits, AVG(v.spend_inr) AS avg_spend,
                 EXISTS (SELECT 1 FROM redemptions r WHERE r.customer_id = v.customer_id) AS redeemed
          FROM visits v GROUP BY v.customer_id)
        SELECT CASE redeemed WHEN 1 THEN 'Redeemed a reward' ELSE 'Never redeemed' END AS segment,
               COUNT(*) AS members, ROUND(AVG(visits), 1) AS avg_visits,
               ROUND(AVG(avg_spend)) AS avg_ticket_inr
        FROM per_customer GROUP BY redeemed ORDER BY redeemed DESC""",

    "busy_hours": """
        SELECT CAST(strftime('%w', visited_at) AS INT) AS weekday,
               CAST(strftime('%H', visited_at) AS INT) AS hour, COUNT(*) AS visits
        FROM visits GROUP BY weekday, hour""",
}


def run_all(db_path: Path = DEFAULT_DB) -> dict[str, dict]:
    """Run every query; returns {name: {"columns": [...], "rows": [...]}}."""
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    try:
        out = {}
        for name, sql in QUERIES.items():
            cur = con.execute(sql)
            out[name] = {"columns": [c[0] for c in cur.description], "rows": cur.fetchall()}
        return out
    finally:
        con.close()


def as_dicts(result: dict) -> list[dict]:
    return [dict(zip(result["columns"], r)) for r in result["rows"]]
