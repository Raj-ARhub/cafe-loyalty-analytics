"""Simulated data for a gamified cafe-loyalty programme in Ahmedabad.

All data is synthetic (no real customers or cafes). Customers earn points per visit and
per rupee spent, climb cafe and city leaderboards, and redeem rewards.
"""
from __future__ import annotations

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "loyalty.db"

POINTS_PER_VISIT = 10
RUPEES_PER_POINT = 20  # +1 point for every INR 20 spent

SCHEMA = """
CREATE TABLE cafes (
    cafe_id INTEGER PRIMARY KEY, name TEXT NOT NULL, area TEXT NOT NULL, joined_on TEXT NOT NULL
);
CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY, username TEXT NOT NULL, signup_date TEXT NOT NULL,
    home_cafe_id INTEGER REFERENCES cafes(cafe_id)
);
CREATE TABLE visits (
    visit_id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    cafe_id INTEGER NOT NULL REFERENCES cafes(cafe_id), visited_at TEXT NOT NULL,
    spend_inr REAL NOT NULL, points INTEGER NOT NULL
);
CREATE TABLE rewards (
    reward_id INTEGER PRIMARY KEY, name TEXT NOT NULL, points_cost INTEGER NOT NULL
);
CREATE TABLE redemptions (
    redemption_id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    cafe_id INTEGER NOT NULL REFERENCES cafes(cafe_id), reward_id INTEGER NOT NULL
        REFERENCES rewards(reward_id), redeemed_at TEXT NOT NULL
);
CREATE INDEX idx_visits_customer ON visits(customer_id);
CREATE INDEX idx_visits_cafe ON visits(cafe_id);
"""

CAFES = [("Brew Lane", "Navrangpura"), ("Chai & Code", "Prahlad Nagar"),
         ("Bean Theory", "Bodakdev"), ("The Daily Grind", "Satellite"),
         ("Kulhad Coffee Co.", "Vastrapur"), ("Roast Republic", "SG Highway"),
         ("Cafe Pinwheel", "Law Garden"), ("Third Wave Corner", "Thaltej")]
REWARDS = [("Free cookie", 60), ("Free cappuccino", 120), ("Free cold brew", 160),
           ("Brunch for two", 400)]
ADJ = ["chill", "brew", "latte", "mocha", "espresso", "cold", "filter", "masala", "frappe", "bean"]
NOUN = ["ninja", "lover", "addict", "queen", "king", "hunter", "boss", "fan", "nerd", "pro"]


def _visit_time(rng: random.Random, day: datetime) -> datetime:
    # Busy 8-10am and 5-10pm; weekends busier overall (handled by caller).
    hour = rng.choices(range(8, 24), weights=[6, 7, 4, 3, 3, 4, 4, 3, 4, 7, 9, 10, 9, 7, 4, 2])[0]
    return day.replace(hour=hour, minute=rng.randint(0, 59))


def build_db(path: Path = DEFAULT_DB, seed: int = 7, n_customers: int = 1500,
             start: datetime = datetime(2026, 6, 1), months: int = 6) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    rng = random.Random(seed)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)

    end = start + timedelta(days=30 * months)
    for cid, (name, area) in enumerate(CAFES, 1):
        con.execute("INSERT INTO cafes VALUES (?,?,?,?)", (cid, name, area, start.date().isoformat()))
    for rid, (name, cost) in enumerate(REWARDS, 1):
        con.execute("INSERT INTO rewards VALUES (?,?,?)", (rid, name, cost))

    # Some cafes are more popular; customers have different engagement levels.
    cafe_pop = [1.6, 1.3, 1.2, 1.0, 1.0, 0.8, 0.7, 0.5]
    visit_id = redemption_id = 0
    for cust in range(1, n_customers + 1):
        signup = start + timedelta(days=int(rng.random() ** 1.5 * (end - start).days * 0.9))
        home = rng.choices(range(1, len(CAFES) + 1), weights=cafe_pop)[0]
        con.execute("INSERT INTO customers VALUES (?,?,?,?)",
                    (cust, f"{rng.choice(ADJ)}_{rng.choice(NOUN)}{rng.randint(1, 999)}",
                     signup.date().isoformat(), home))

        engagement = rng.choices(["power", "regular", "casual", "one_time"],
                                 weights=[8, 25, 40, 27])[0]
        weekly_rate = {"power": 3.0, "regular": 1.2, "casual": 0.35, "one_time": 0}[engagement]
        # Churn: active lifetime in days (gamified users with streaks stay longer).
        lifetime = {"power": 400, "regular": rng.randint(60, 300),
                    "casual": rng.randint(20, 120), "one_time": 0}[engagement]
        balance = 0

        day = signup
        first = True
        while day < min(end, signup + timedelta(days=lifetime + 1)):
            weekend = day.weekday() >= 5
            p = weekly_rate / 7 * (1.5 if weekend else 0.85)
            if first or rng.random() < p:
                cafe = home if rng.random() < 0.7 else rng.choices(
                    range(1, len(CAFES) + 1), weights=cafe_pop)[0]
                spend = round(max(90, rng.gauss(260 if weekend else 210, 80)), 0)
                points = POINTS_PER_VISIT + int(spend // RUPEES_PER_POINT)
                visit_id += 1
                when = _visit_time(rng, day)
                con.execute("INSERT INTO visits VALUES (?,?,?,?,?,?)",
                            (visit_id, cust, cafe, when.isoformat(sep=" "), spend, points))
                balance += points
                # Redeem sometimes when they can afford a reward.
                affordable = [(i, c) for i, (_, c) in enumerate(REWARDS, 1) if c <= balance]
                if affordable and rng.random() < 0.35:
                    rid, cost = rng.choice(affordable)
                    redemption_id += 1
                    con.execute("INSERT INTO redemptions VALUES (?,?,?,?,?)",
                                (redemption_id, cust, cafe, rid, when.isoformat(sep=" ")))
                    balance -= cost
                first = False
            day += timedelta(days=1)
    con.commit()
    con.close()
    return path
