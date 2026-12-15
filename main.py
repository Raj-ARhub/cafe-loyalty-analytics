"""Generate the loyalty dataset, run the SQL analyses and build the dashboard.

    python main.py --demo      # rule-based insights (offline)
    python main.py             # insights written by Claude (`ant auth login` or ANTHROPIC_API_KEY)
"""
from __future__ import annotations

import argparse
from pathlib import Path

from loyalty.analysis import run_all
from loyalty.dashboard import build_dashboard
from loyalty.insights import ClaudeInsights, RuleInsights
from loyalty.simulate import DEFAULT_DB, build_db

OUT = Path(__file__).resolve().parent / "outputs" / "dashboard.html"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true", help="Rule-based insights, no API key.")
    parser.add_argument("--rebuild", action="store_true", help="Regenerate the simulated data.")
    args = parser.parse_args()

    if args.rebuild or not DEFAULT_DB.exists():
        build_db()
        print(f"Simulated data written to {DEFAULT_DB}")

    results = run_all()
    engine = RuleInsights() if args.demo else ClaudeInsights()
    insights = engine.generate(results)
    source = "rule-based analysis" if args.demo else "Claude"
    path = build_dashboard(results, insights, OUT, source)

    print("\nInsights:")
    for i in insights:
        print(f" - {i}")
    print(f"\nDashboard: {path}")


if __name__ == "__main__":
    main()
