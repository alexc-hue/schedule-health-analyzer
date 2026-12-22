"""Regression tests for bugs fixed in commit cb6b6f9 ("Fix double-counting,
crash, and score-cap bugs from code review"). Each one fails with its fix
reverted.

The sections marked 1.2.2 and 1.3.0 at the end cover those releases' fixes.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

import analyzer
from analyzer import status_tag
from src.cpm import run_cpm
from src.metrics import compare_schedules, load_activities, schedule_health_score

START = pd.Timestamp("2026-01-01")


def _activities(**overrides):
    data = {
        "activity_id": ["A", "B"],
        "predecessors": [[], ["A"]],
        "activity_name": ["First", "Second"],
        "phase": ["P1", "P1"],
        "status": ["Complete", "In Progress"],
        "percent_complete": [100, 50],
        "baseline_duration_days": [4, 6],
        "current_duration_days": [4, 6],
    }
    data.update(overrides)
    return pd.DataFrame(data)


def test_duplicate_activity_id_is_counted_once():
    """A repeated activity_id in the input must not double-count that
    activity in the comparison (and so in every percentage built on it)."""
    activities = pd.concat([_activities(), _activities().iloc[[1]]], ignore_index=True)
    baseline = run_cpm(activities, "baseline_duration_days", START)
    current = run_cpm(activities, "current_duration_days", START)

    comparison = compare_schedules(activities, baseline, current)

    assert len(comparison) == 2
    assert comparison["activity_id"].is_unique


def test_fractional_durations_are_rounded_not_truncated():
    """20.9 days has to schedule as 21, not 20."""
    activities = _activities(
        activity_id=["A"], predecessors=[[]], activity_name=["Only"], phase=["P1"],
        status=["Not Started"], percent_complete=[0],
        baseline_duration_days=[20.9], current_duration_days=[20.9],
    )
    result = run_cpm(activities, "current_duration_days", START)
    assert result.project_finish == START + pd.Timedelta(days=21)


def test_slip_component_is_capped_at_its_documented_max():
    """Finishing ahead of baseline can't push the slip component past 50."""
    activities = _activities()
    baseline = run_cpm(activities, "baseline_duration_days", START)
    current = run_cpm(activities, "current_duration_days", START)
    comparison = compare_schedules(activities, baseline, current)

    score = schedule_health_score(
        comparison,
        baseline_finish=baseline.project_finish,
        current_finish=baseline.project_finish - pd.Timedelta(days=15),
    )

    assert score["schedule_score"] == pytest.approx(50.0)


def test_in_progress_with_blank_percent_complete_does_not_crash():
    row = {"status": "In Progress", "percent_complete": float("nan")}
    assert status_tag(row) == "in progress (% complete unknown)"


@pytest.mark.parametrize(
    ("status", "expected"),
    [("COMPLETE", "actual"), (" complete ", "actual")],
)
def test_status_matching_ignores_case_and_whitespace(status, expected):
    assert status_tag({"status": status, "percent_complete": 0}) == expected


def test_in_progress_status_matching_ignores_case():
    assert status_tag({"status": " IN PROGRESS ", "percent_complete": 40}) == "in progress 40%"


# --- 1.2.2 -------------------------------------------------------------------

def _tied_comparison(n: int = 200) -> pd.DataFrame:
    """Many rows sharing a handful of start dates and erosion values, in a known input order."""
    rng = np.random.default_rng(0)
    return pd.DataFrame({
        "activity_id": [f"A{i:03d}" for i in range(n)],
        "is_critical": True,
        "current_start": pd.Timestamp("2026-01-01") + pd.to_timedelta(rng.integers(0, 3, n), unit="D"),
        "float_erosion": rng.integers(0, 3, n),
    })


def _ties_keep_input_order(rows: pd.DataFrame, key: str) -> bool:
    return all(list(group.index) == sorted(group.index) for _, group in rows.groupby(key))


def test_critical_path_ties_keep_input_order():
    """The default sort isn't stable, so tied start dates could swap order between runs."""
    assert _ties_keep_input_order(analyzer.critical_path_rows(_tied_comparison()), "current_start")


def test_top_erosion_ties_keep_input_order():
    comparison = _tied_comparison()
    assert _ties_keep_input_order(analyzer.top_erosion_rows(comparison, n=len(comparison)), "float_erosion")


def test_float_erosion_chart_draws_one_bar_per_activity_with_duplicate_names(monkeypatch, tmp_path):
    """Activity names used to be the bar positions, so two activities with the same
    name were drawn as one bar."""
    comparison = pd.DataFrame({
        "activity_id": ["A", "B", "C"],
        "activity_name": ["Cable pull", "Cable pull", "Terminations"],
        "float_erosion": [3, 12, 5],
    })
    real_close = plt.close
    figures = []
    monkeypatch.setattr(analyzer, "ASSETS_DIR", str(tmp_path))
    monkeypatch.setattr(plt, "close", figures.append)
    analyzer.chart_float_erosion(comparison)
    monkeypatch.undo()

    ax = figures[0].axes[0]
    bar_positions = {round(bar.get_y(), 6) for bar in ax.patches}
    tick_labels = [label.get_text() for label in ax.get_yticklabels()]
    real_close(figures[0])
    assert len(bar_positions) == 3
    assert tick_labels.count("Cable pull") == 2


# --- 1.3.0 -------------------------------------------------------------------

HEADER = ("activity_id,activity_name,phase,predecessors,baseline_duration_days,"
          "current_duration_days,status,percent_complete\n")


@pytest.mark.parametrize("rows, expected", [
    # Several predecessors on one row: the column is text, the IDs were numbers.
    ("10,A,P,,4,4,Complete,100\n20,B,P,10,6,6,Not Started,0\n30,C,P,10;20,5,5,Not Started,0\n",
     [("10", []), ("20", ["10"]), ("30", ["10", "20"])]),
    # One predecessor each: with the blank first row, 10 used to come back as "10.0".
    ("10,A,P,,4,4,Complete,100\n20,B,P,10,6,6,Not Started,0\n", [("10", []), ("20", ["10"])]),
    # Spaces were stripped from predecessors but not from the IDs they point to.
    ("A1 ,A,P,,4,4,Complete,100\nA2,B,P,A1,6,6,Not Started,0\n", [("A1", []), ("A2", ["A1"])]),
])
def test_numeric_and_padded_ids_load_and_schedule(tmp_path, rows, expected):
    path = tmp_path / "activities.csv"
    path.write_text(HEADER + rows, encoding="utf-8")
    activities = load_activities(str(path))
    assert list(zip(activities["activity_id"], activities["predecessors"])) == expected
    assert run_cpm(activities, "current_duration_days", START).project_finish > START


def test_on_plan_score_is_the_score_with_no_delay():
    """A and B in sequence are both critical, so even on plan they score 75.
    B then overruns by 10 days: that costs 15 of the 75."""
    activities = _activities(current_duration_days=[4, 16])
    baseline = run_cpm(activities, "baseline_duration_days", START)
    current = run_cpm(activities, "current_duration_days", START)
    comparison = compare_schedules(activities, baseline, current)
    score = schedule_health_score(comparison, baseline.project_finish, current.project_finish)
    assert analyzer.on_plan_score(activities, baseline) == pytest.approx(75.0)
    assert score["total_score"] == pytest.approx(60.0)


def _run_sample(monkeypatch, tmp_path):
    monkeypatch.setattr(analyzer, "ASSETS_DIR", str(tmp_path))
    analyzer.main()


def test_both_reports_print_the_on_plan_score(monkeypatch, tmp_path, capsys):
    _run_sample(monkeypatch, tmp_path)
    note = "(83.9 with every activity on plan)"
    assert note in capsys.readouterr().out
    assert note in (tmp_path / "report.md").read_text(encoding="utf-8")


def test_report_md_has_the_same_line_endings_on_every_system(monkeypatch, tmp_path):
    _run_sample(monkeypatch, tmp_path)
    assert b"\r" not in (tmp_path / "report.md").read_bytes()


def test_gantt_legend_does_not_cover_the_bars(monkeypatch, tmp_path):
    """It sat on the current bars of the last two activities, which show the slip."""
    figures = []
    real_close = plt.close
    monkeypatch.setattr(plt, "close", figures.append)
    _run_sample(monkeypatch, tmp_path)
    monkeypatch.undo()
    fig = figures[0]
    ax = fig.axes[0]
    renderer = fig.canvas.get_renderer()
    legend = ax.get_legend().get_window_extent(renderer)
    assert not legend.overlaps(ax.get_window_extent(renderer))
    assert fig.bbox.contains(legend.x1, legend.y1)  # and it isn't cut off
    for figure in figures:
        real_close(figure)
