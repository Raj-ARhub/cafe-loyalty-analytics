"""Turn the metrics into plain-English insights for cafe owners.

ClaudeInsights sends only aggregated metrics (no customer-level data) to the model.
RuleInsights computes the same kind of findings with simple rules for the offline demo.
"""
from __future__ import annotations

import json
import os

from .analysis import as_dicts

MODEL = os.getenv("CLAUDE_MODEL", "claude-opus-5-5")

PROMPT = """You are a data analyst for a gamified cafe-loyalty app in Ahmedabad. Below are
aggregated metrics from the programme (simulated data). Write 5 insights for the partner
cafes and the product team. Each insight: one bold headline, one sentence with the supporting
numbers, and one concrete recommended action. Be careful with causality: say "is associated
with" unless the data shows cause. Use only the numbers provided.

Metrics (JSON):
{metrics}"""


def summarise(results: dict) -> dict:
    """Small, aggregated payload for the model (and for humans)."""
    return {k: as_dicts(results[k]) for k in
            ("kpis", "cafe_leaderboard", "monthly_trend", "retention_cohorts", "rewards",
             "redeemers_vs_not")}


class ClaudeInsights:
    def __init__(self):
        import anthropic

        self.client = anthropic.Anthropic()  # `ant auth login` profile or ANTHROPIC_API_KEY

    def generate(self, results: dict) -> list[str]:
        response = self.client.beta.messages.create(
            model=MODEL,
            max_tokens=4000,
            messages=[{"role": "user", "content": PROMPT.format(
                metrics=json.dumps(summarise(results), default=str))}],
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            return RuleInsights().generate(results)
        text = "".join(b.text for b in response.content if b.type == "text").strip()
        return [p.strip() for p in text.split("\n\n") if p.strip()]


class RuleInsights:
    def generate(self, results: dict) -> list[str]:
        k = as_dicts(results["kpis"])[0]
        cafes = as_dicts(results["cafe_leaderboard"])
        cohorts = [c for c in as_dicts(results["retention_cohorts"]) if c["month_1"] is not None]
        rewards = as_dicts(results["rewards"])
        seg = {s["segment"]: s for s in as_dicts(results["redeemers_vs_not"])}
        out = []

        top, bottom = cafes[0], cafes[-1]
        out.append(f"**{top['cafe']} leads the cafe leaderboard.** {top['visits']:,} visits and "
                   f"{top['loyal_pct']}% of its customers came 3+ times, vs {bottom['loyal_pct']}% at "
                   f"{bottom['cafe']}. Action: run a joint 'double points week' at "
                   f"{bottom['cafe']} to lift repeat visits.")

        if cohorts:
            m1 = sum(c["month_1"] for c in cohorts) / len(cohorts)
            m3 = [c["month_3"] for c in cohorts if c["month_3"] is not None]
            later = (f"falls to about {sum(m3) / len(m3):.0f}% by the third month" if m3
                     else "keeps falling after that")
            out.append(f"**About {m1:.0f}% of new members come back the next month.** Retention "
                       f"{later}. Action: send a streak reminder and bonus points on day 21 "
                       f"after the first visit.")

        r, n = seg.get("Redeemed a reward"), seg.get("Never redeemed")
        if r and n:
            out.append(f"**Members who redeem a reward visit far more often.** Redeemers average "
                       f"{r['avg_visits']} visits vs {n['avg_visits']} for others; this is "
                       f"associated with, not proof of, rewards driving visits. Action: A/B test a "
                       f"lower first-reward threshold to see if early redemption causes more visits.")

        popular, rare = rewards[0], rewards[-1]
        out.append(f"**'{popular['reward']}' is the most redeemed reward** "
                   f"({popular['redemptions']:,} times) while '{rare['reward']}' was redeemed "
                   f"{rare['redemptions']} times. Action: add a mid-tier reward around 250 points "
                   f"to keep high-point members motivated.")

        out.append(f"**The programme has {k['members']:,} members with {k['visits_per_member']} "
                   f"visits each on average** and an average ticket of INR {k['avg_ticket_inr']:.0f} "
                   f"({k['repeat_rate_pct']}% repeat rate). Action: track these KPIs weekly per "
                   f"cafe in the partner dashboard.")
        return out
