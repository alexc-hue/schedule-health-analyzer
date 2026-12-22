"""
Schedule Health Analyzer
-------------------------
Runs the Critical Path Method over a fictional project's activity network
twice (baseline durations, current/re-estimated durations), compares the two
schedules, and produces a schedule health report: forecast slip, float
erosion by activity, critical/near-critical concentration, and a composite
0-100 health score.

Run:
    pip install -r requirements.txt
    python analyzer.py
"""

import os

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src import chart_style, metrics

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")

# Edit this to match your own project: see README ("point this at your
# own data"). It isn't read from the CSV: PROJECT_START is this fictional
# schedule's own starting assumption.
PROJECT_START = "2026-01-05"


def status_tag(row) -> str:
    status = str(row["status"]).strip().lower()
    if status == "complete":
        return "actual"
    if status == "in progress":
        pct = row["percent_complete"]
        if pd.isna(pct):
            return "in progress (% complete unknown)"
        return f"in progress {int(pct)}%"
    return "forecast"


def criticality_tag(row) -> str:
    if row["is_critical"]:
        return "CRITICAL"
    if row["is_near_critical"]:
        return "near-critical"
    return "ok"


def critical_path_rows(comparison):
    """Rows on the current critical path, in schedule order (ties keep input order)."""
    return comparison[comparison["is_critical"]].sort_values("current_start", kind="stable")


def top_erosion_rows(comparison, n: int = 6):
    """Top-n activities by float erosion (baseline float lost), most eroded first
    (ties keep input order)."""
    return comparison.sort_values("float_erosion", ascending=False, kind="stable").head(n)


def print_report(comparison, score, on_plan, baseline_finish, current_finish) -> None:
    print("=" * 64)
    print("SCHEDULE HEALTH REPORT")
    print("=" * 64)
    print(f"Schedule Health Score: {score['total_score']} / 100  ({on_plan} with every activity on plan)")
    print(f"  - Slip component:          {score['schedule_score']} / 50")
    print(f"  - Float erosion component: {score['erosion_score']} / 25")
    print(f"  - Critical concentration:  {score['concentration_score']} / 25")
    print()
    print(f"Baseline finish:  {baseline_finish.date()}")
    print(f"Current forecast: {current_finish.date()}  ({score['slip_days']:+d} days)")
    print(f"Activities with eroded float (>= {metrics.EROSION_THRESHOLD_DAYS}d lost): "
          f"{score['pct_activities_eroded']}%")
    print(f"Activities critical or near-critical: {score['pct_activities_critical_or_near']}%")

    print()
    print("-" * 64)
    print("CRITICAL PATH (current schedule)")
    print("-" * 64)
    critical = critical_path_rows(comparison)
    for _, row in critical.iterrows():
        print(f"  {row['activity_id']:<5} {row['activity_name']:<42} "
              f"{row['current_start'].date()} -> {row['current_finish'].date()}  "
              f"[{status_tag(row)}]")

    print()
    print("-" * 64)
    print("TOP FLOAT EROSION (baseline float lost)")
    print("-" * 64)
    top_erosion = top_erosion_rows(comparison)
    for _, row in top_erosion.iterrows():
        print(f"  {row['activity_id']:<5} {row['activity_name']:<42} "
              f"erosion={row['float_erosion']:+3d}d  "
              f"current_float={row['current_float']:+3d}d  [{criticality_tag(row)}]")


def write_report_markdown(comparison, score, on_plan, baseline_finish, current_finish) -> None:
    lines = [
        "# Schedule Health Report",
        "",
        f"**Schedule Health Score: {score['total_score']} / 100** ({on_plan} with every activity on plan)",
        "",
        "| Component | Score |",
        "|---|---|",
        f"| Slip | {score['schedule_score']} / 50 |",
        f"| Float erosion | {score['erosion_score']} / 25 |",
        f"| Critical concentration | {score['concentration_score']} / 25 |",
        "",
        f"**Baseline finish:** {baseline_finish.date()}  ",
        f"**Current forecast:** {current_finish.date()} ({score['slip_days']:+d} days)  ",
        f"**Activities with eroded float (>= {metrics.EROSION_THRESHOLD_DAYS}d lost):** "
        f"{score['pct_activities_eroded']}%  ",
        f"**Activities critical or near-critical:** {score['pct_activities_critical_or_near']}%",
        "",
        "## Critical Path (current schedule)",
        "",
        "| Activity | Start | Finish | Status |",
        "|---|---|---|---|",
    ]
    critical = critical_path_rows(comparison)
    for _, row in critical.iterrows():
        lines.append(
            f"| {row['activity_name']} | {row['current_start'].date()} "
            f"| {row['current_finish'].date()} | {status_tag(row)} |"
        )

    lines += ["", "## Top Float Erosion (baseline float lost)", "",
              "| Activity | Erosion | Current Float | Status |",
              "|---|---|---|---|"]
    top_erosion = top_erosion_rows(comparison)
    for _, row in top_erosion.iterrows():
        lines.append(
            f"| {row['activity_name']} | {row['float_erosion']:+d}d "
            f"| {row['current_float']:+d}d | {criticality_tag(row)} |"
        )
    lines.append("")

    with open(os.path.join(ASSETS_DIR, "report.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


# Charts show at most this many activities. Past a few dozen bars the labels
# are unreadable at a fixed figure size, and drawing thousands of labelled
# bars is what made large schedules slow. The full list is always in the
# console report and assets/report.md.
CHART_TOP_N = 30


def _gantt_rows(comparison):
    """The activities the Gantt shows: all of them up to CHART_TOP_N, beyond
    that the CHART_TOP_N with the least current float, kept in schedule order."""
    if len(comparison) <= CHART_TOP_N:
        return comparison
    keep = comparison.sort_values(["current_float", "current_start"], kind="stable").index[:CHART_TOP_N]
    return comparison.loc[comparison.index.isin(keep)]


def chart_baseline_vs_current(comparison) -> None:
    shown = _gantt_rows(comparison)
    fig, ax = plt.subplots(figsize=(10, 7))
    colors = {"CRITICAL": chart_style.STATUS_CRITICAL, "near-critical": chart_style.STATUS_WARNING,
              "ok": chart_style.STATUS_GOOD}
    positions = np.arange(len(shown))
    b_start = mdates.date2num(shown["baseline_start"])
    c_start = mdates.date2num(shown["current_start"])
    ax.barh(positions - 0.15, mdates.date2num(shown["baseline_finish"]) - b_start, left=b_start,
            height=0.3, color=chart_style.BASELINE)
    tags = [criticality_tag(row) for row in shown[["is_critical", "is_near_critical"]].to_dict("records")]
    ax.barh(positions + 0.15, mdates.date2num(shown["current_finish"]) - c_start, left=c_start,
            height=0.3, color=[colors[t] for t in tags])

    ax.set_yticks(range(len(shown)))
    ax.set_yticklabels(shown["activity_name"], fontsize=8)
    ax.invert_yaxis()
    ax.xaxis_date()
    title = "Baseline vs Current Schedule, by criticality"
    if len(shown) < len(comparison):
        title += f" ({len(shown)} least-float of {len(comparison)} activities)"
    ax.set_title(title)
    handles = [plt.Rectangle((0, 0), 1, 1, color=chart_style.BASELINE, label="Baseline")]
    handles += [plt.Rectangle((0, 0), 1, 1, color=c, label=k) for k, c in colors.items()]
    # Beside the plot: inside it, the legend hid the last current bars, which
    # are where the slip shows.
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(1.01, 1), fontsize=8)
    ax.grid(color=chart_style.GRID, linewidth=0.6, axis="x")
    chart_style.apply_chrome(fig, ax)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(os.path.join(ASSETS_DIR, "baseline_vs_current.png"), dpi=140, facecolor=chart_style.CHART_BG)
    plt.close(fig)


def chart_float_erosion(comparison) -> None:
    ranked = comparison.sort_values("float_erosion", ascending=True, kind="stable")
    if len(ranked) > CHART_TOP_N:
        ranked = ranked.tail(CHART_TOP_N)
    colors = [chart_style.STATUS_CRITICAL if v >= metrics.EROSION_THRESHOLD_DAYS else chart_style.STATUS_GOOD
              for v in ranked["float_erosion"]]
    fig, ax = plt.subplots(figsize=(9, 6))
    # Integer positions, not names: two activities with the same name would
    # otherwise share one category and be drawn as a single bar.
    positions = np.arange(len(ranked))
    ax.barh(positions, ranked["float_erosion"], color=colors)
    ax.set_yticks(positions)
    ax.set_yticklabels(ranked["activity_name"])
    threshold_line = ax.axvline(
        metrics.EROSION_THRESHOLD_DAYS, color=chart_style.BASELINE, linestyle="--", linewidth=1,
        label=f"Erosion threshold ({metrics.EROSION_THRESHOLD_DAYS}d)",
    )
    ax.set_xlabel("Float erosion (days lost vs baseline float)")
    title = "Float Erosion by Activity"
    if len(ranked) < len(comparison):
        title += f" (top {len(ranked)} of {len(comparison)})"
    ax.set_title(title)
    handles = [
        plt.Rectangle((0, 0), 1, 1, color=chart_style.STATUS_CRITICAL,
                      label=f"At or over threshold (>= {metrics.EROSION_THRESHOLD_DAYS}d)"),
        plt.Rectangle((0, 0), 1, 1, color=chart_style.STATUS_GOOD,
                      label=f"Under threshold (< {metrics.EROSION_THRESHOLD_DAYS}d)"),
        threshold_line,
    ]
    ax.legend(handles=handles, loc="lower right", fontsize=8)
    ax.grid(color=chart_style.GRID, linewidth=0.6, axis="x")
    chart_style.apply_chrome(fig, ax)
    fig.tight_layout()
    fig.savefig(os.path.join(ASSETS_DIR, "float_erosion.png"), dpi=140, facecolor=chart_style.CHART_BG)
    plt.close(fig)


def on_plan_score(activities, baseline) -> float:
    """The health score if every activity had kept its baseline duration.

    It is below 100 for any network: there is always a critical path, and the
    concentration component counts it. Without this figure beside it, a score
    can look like delay when part of it is the shape of the network."""
    comparison = metrics.compare_schedules(activities, baseline, baseline)
    return metrics.schedule_health_score(comparison, baseline.project_finish, baseline.project_finish)["total_score"]


def main() -> None:
    os.makedirs(ASSETS_DIR, exist_ok=True)

    activities = metrics.load_activities(os.path.join(DATA_DIR, "activities.csv"))
    baseline, current = metrics.run_baseline_and_current(activities, PROJECT_START)
    comparison = metrics.compare_schedules(activities, baseline, current)
    score = metrics.schedule_health_score(comparison, baseline.project_finish, current.project_finish)
    on_plan = on_plan_score(activities, baseline)

    print_report(comparison, score, on_plan, baseline.project_finish, current.project_finish)
    chart_baseline_vs_current(comparison)
    chart_float_erosion(comparison)
    write_report_markdown(comparison, score, on_plan, baseline.project_finish, current.project_finish)

    print()
    print("-" * 64)
    print(f"Charts and report.md saved to {ASSETS_DIR}")


if __name__ == "__main__":
    main()
