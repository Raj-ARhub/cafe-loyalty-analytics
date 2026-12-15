"""Build a single self-contained HTML dashboard (charts embedded as images)."""
from __future__ import annotations

import base64
import html
import io
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from .analysis import as_dicts  # noqa: E402

BLUE, ORANGE, GREY = "#2563eb", "#f59e0b", "#94a3b8"
WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]


def _png(fig) -> str:
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=110)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def _style(ax, title):
    ax.set_title(title, loc="left", fontsize=11, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.25)


def chart_monthly(results) -> str:
    rows = as_dicts(results["monthly_trend"])
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    months = [r["month"] for r in rows]
    ax.plot(months, [r["visits"] for r in rows], marker="o", color=BLUE, label="Visits")
    ax.plot(months, [r["active_members"] for r in rows], marker="o", color=ORANGE,
            label="Active members")
    ax.legend(frameon=False)
    _style(ax, "Monthly visits and active members")
    return _png(fig)


def chart_cafes(results) -> str:
    rows = as_dicts(results["cafe_leaderboard"])[::-1]
    fig, ax = plt.subplots(figsize=(6.4, 3.2))
    ax.barh([r["cafe"] for r in rows], [r["visits"] for r in rows], color=BLUE)
    for i, r in enumerate(rows):
        ax.text(r["visits"], i, f"  {r['loyal_pct']}% loyal", va="center", fontsize=8, color="#334155")
    _style(ax, "Cafe leaderboard (visits, % loyal)")
    ax.grid(axis="x", alpha=0.25)
    ax.set_xlim(0, max(r["visits"] for r in rows) * 1.25)
    return _png(fig)


def chart_rewards(results) -> str:
    rows = as_dicts(results["rewards"])
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    ax.bar([f"{r['reward']}\n({r['points_cost']} pts)" for r in rows],
           [r["redemptions"] for r in rows], color=[BLUE, BLUE, GREY, GREY])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _style(ax, "Reward redemptions")
    return _png(fig)


def chart_hours(results) -> str:
    grid = [[0] * 16 for _ in range(7)]
    for r in as_dicts(results["busy_hours"]):
        if 8 <= r["hour"] < 24:
            grid[r["weekday"]][r["hour"] - 8] = r["visits"]
    order = [1, 2, 3, 4, 5, 6, 0]  # Mon..Sun
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    im = ax.imshow([grid[d] for d in order], aspect="auto", cmap="Blues")
    ax.set_yticks(range(7), [WEEKDAYS[d] for d in order])
    ax.set_xticks(range(0, 16, 2), [f"{h}:00" for h in range(8, 24, 2)])
    fig.colorbar(im, ax=ax, fraction=0.03)
    ax.set_title("When members visit (visits by day and hour)", loc="left", fontsize=11,
                 fontweight="bold")
    return _png(fig)


def _table(result, columns=None, fmt=None) -> str:
    rows = as_dicts(result)
    columns = columns or result["columns"]
    fmt = fmt or {}

    def cell(col, v):
        if v is None:
            return "–"
        if col in fmt:
            return fmt[col](v)
        if isinstance(v, float):
            return f"{v:,.1f}" if v % 1 else f"{v:,.0f}"
        return f"{v:,}" if isinstance(v, int) else html.escape(str(v))

    head = "".join(f"<th>{html.escape(c.replace('_', ' '))}</th>" for c in columns)
    body = "".join("<tr>" + "".join(f"<td>{cell(c, r[c])}</td>" for c in columns) + "</tr>"
                   for r in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _md_bold(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", html.escape(text))


def build_dashboard(results: dict, insights: list[str], out_path: Path, source: str) -> Path:
    k = as_dicts(results["kpis"])[0]
    cards = [("Members", f"{k['members']:,}"), ("Visits", f"{k['visits']:,}"),
             ("Revenue", f"₹{k['revenue_inr'] / 100000:.1f} lakh"),
             ("Avg ticket", f"₹{k['avg_ticket_inr']:.0f}"),
             ("Repeat rate", f"{k['repeat_rate_pct']}%"),
             ("Members who redeemed", f"{k['redeemer_pct']}%")]
    cards_html = "".join(f'<div class="card"><div class="v">{v}</div><div class="l">{l}</div></div>'
                         for l, v in cards)
    img = lambda b64: f'<img src="data:image/png;base64,{b64}" alt="chart">'  # noqa: E731
    insights_html = "".join(f"<li>{_md_bold(i)}</li>" for i in insights)
    pct = {c: (lambda v: f"{v:.1f}%") for c in ("month_1", "month_2", "month_3")}

    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cafe Loyalty Analytics</title>
<style>
 body {{ font-family: "Segoe UI", system-ui, sans-serif; margin: 0; background: #f8fafc; color: #0f172a; }}
 header {{ background: #0f172a; color: white; padding: 22px 32px; }}
 header h1 {{ margin: 0; font-size: 22px; }} header p {{ margin: 4px 0 0; color: #cbd5e1; font-size: 13px; }}
 main {{ max-width: 1180px; margin: 0 auto; padding: 22px; }}
 .cards {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; }}
 .card {{ background: white; border-radius: 10px; padding: 14px; box-shadow: 0 1px 3px #0001; }}
 .card .v {{ font-size: 22px; font-weight: 700; color: {BLUE}; }} .card .l {{ font-size: 12px; color: #64748b; }}
 .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; }}
 .panel {{ background: white; border-radius: 10px; padding: 14px; box-shadow: 0 1px 3px #0001; }}
 .panel h2 {{ font-size: 14px; margin: 0 0 8px; }} img {{ width: 100%; }}
 table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
 th {{ text-align: left; color: #64748b; font-weight: 600; border-bottom: 1px solid #e2e8f0; padding: 5px; text-transform: capitalize; }}
 td {{ padding: 5px; border-bottom: 1px solid #f1f5f9; }}
 ul.insights li {{ margin-bottom: 9px; line-height: 1.45; font-size: 14px; }}
 footer {{ color: #94a3b8; font-size: 12px; text-align: center; padding: 18px; }}
 @media (max-width: 800px) {{ .cards {{ grid-template-columns: repeat(2, 1fr); }} .grid {{ grid-template-columns: 1fr; }} }}
</style></head><body>
<header><h1>Cafe Loyalty Analytics: Ahmedabad partner network</h1>
<p>Gamified rewards &amp; leaderboards · 8 partner cafes · simulated data for demonstration · insights by {html.escape(source)}</p></header>
<main>
<div class="cards">{cards_html}</div>
<div class="panel" style="margin-top:16px"><h2>Key insights</h2><ul class="insights">{insights_html}</ul></div>
<div class="grid">
 <div class="panel">{img(chart_monthly(results))}</div>
 <div class="panel">{img(chart_cafes(results))}</div>
 <div class="panel"><h2>City leaderboard: top 10 members by points</h2>{_table(results["city_leaderboard"])}</div>
 <div class="panel"><h2>Cafe champions (#1 member at each cafe)</h2>{_table(results["cafe_champions"])}
   <h2 style="margin-top:14px">Retention by first-visit cohort</h2>{_table(results["retention_cohorts"], fmt=pct)}</div>
 <div class="panel">{img(chart_rewards(results))}</div>
 <div class="panel">{img(chart_hours(results))}</div>
</div>
</main><footer>Built with Python, SQL (SQLite) and matplotlib · Raj Vaghela</footer>
</body></html>"""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8")
    return out_path
