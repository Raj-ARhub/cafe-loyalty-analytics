# Cafe Loyalty Analytics: Gamified Rewards & Leaderboards

End-to-end analytics for a **gamified cafe-loyalty programme**, where customers earn points
per visit, climb cafe and city leaderboards and redeem rewards. The project simulates
six months of activity across 8 partner cafes in Ahmedabad, analyses it with **SQL**, and
produces a one-page **dashboard** with **AI-written insights** for cafe owners.

It is the analytics layer I designed while co-founding **Notchs**, a cafe rewards and
leaderboard app (in development). **All data here is simulated**: no real customers or cafes.

![Dashboard](docs/dashboard.png)

## What it answers

| Question | Technique |
|---|---|
| Which partner cafes drive the most loyal traffic? | Aggregation + `RANK()` window function |
| Who tops the city leaderboard and each cafe's leaderboard? | `RANK()` / `ROW_NUMBER() OVER (PARTITION BY cafe)` |
| How many new members come back 1, 2, 3 months later? | Cohort retention with month offsets (future months shown as blank, not 0%) |
| Which rewards are redeemed, and do redeemers behave differently? | `LEFT JOIN`, `EXISTS`, segment comparison |
| When are cafes busiest? | Day × hour heatmap |

Then the **insights step** turns the aggregated metrics into 5 plain-English findings,
each with a recommended action. It uses Claude, or transparent rules in demo mode. Only
aggregated numbers are sent to the model, never customer-level data, and the prompt
asks for careful wording about correlation vs causation.

## Data model

```
cafes ──< visits >── customers ──< redemptions >── rewards
```

Points rule: **10 points per visit + 1 point per ₹20 spent**. The simulation models
engagement types (power, regular, casual, one-time), churn, weekend and evening peaks,
a "home cafe" preference and reward redemption.

## Quick start

```bash
git clone https://github.com/<your-username>/cafe-loyalty-analytics.git
cd cafe-loyalty-analytics
python -m pip install -r requirements.txt

python main.py --demo          # simulate data, run SQL, build outputs/dashboard.html
ant auth login                 # or set ANTHROPIC_API_KEY
python main.py                 # same, with insights written by Claude
```

Tests: `python -m unittest discover -s tests -t .` (points rule, ranking, retention, dashboard).

## Project structure

```
loyalty/simulate.py   synthetic data generator (SQLite)
loyalty/analysis.py   all metrics as readable SQL queries
loyalty/insights.py   Claude / rule-based insights from aggregated metrics
loyalty/dashboard.py  self-contained HTML dashboard with matplotlib charts
```

## Tech stack

SQL (SQLite: CTEs, window functions, cohort analysis) · Python · matplotlib · HTML/CSS ·
Claude API · unittest

## What I learned

- Designing the event data a loyalty product needs *before* launch, so the metrics are possible.
- Cohort retention and leaderboard logic with window functions.
- Separating correlation from causation in insights (and proposing an A/B test instead).

## Next steps

- Connect to the production database (PostgreSQL / Supabase) once the app launches.
- Per-cafe partner dashboards in Power BI or Streamlit.
- Experiment framework for reward thresholds and streak bonuses.

## Author

**Raj Vaghela**, Co-Founder, Notchs · MSc Data Analytics & Visualization, NCI ·
[LinkedIn](https://www.linkedin.com/in/raj-vaghela-001770311/)
