# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and version numbers
follow [Semantic Versioning](https://semver.org/).

## [1.3.0] - 2026-12-23

No figure changed on the sample data. The report now prints one more, the score with every activity on
plan.

### Added

- The health score is printed with the score the same network gets when every activity is on plan (83.9
  for the sample, against 31.5 now). No network reaches 100, because there is always a critical path.

### Fixed

- Activity IDs that are plain numbers, as in MS Project, stopped the run with "Unknown predecessor id".
  IDs are now read as text, and spaces around them are ignored.
- The legend on the baseline vs current chart covered the current bars of the last two activities. It
  now sits beside the plot.
- `assets/report.md` is written with the same line endings on every system, so running the tool on
  Windows no longer changes the file.
- The README said the tool reads the dates in a scheduling tool. It reads durations and links from a CSV
  and works out the dates.
- The README said the third part of the score shows how concentrated the critical path has become. It
  also depends on the shape of the network.

### Changed

- Limitations now says that float is measured to the current forecast finish, so an activity that causes
  the delay can show no erosion, and that links are finish-to-start only, with no lags or date
  constraints.

## [1.2.5] - 2026-12-22

Documentation release: README only. No code or output changed.

### Changed

- The README lists one data center practice model, since the second is now archived.

## [1.2.4] - 2026-12-10

Documentation release: README only. No code or output changed.

### Changed

- Limitations now says the critical/near-critical share counts finished activities too (five of the
  11 critical activities in the sample data are complete), so that score component describes the
  whole network, not only the remaining work.

## [1.2.3] - 2026-12-10

Documentation release: comments and docstrings only. The code's behaviour and every output are
unchanged.

### Changed

- Docstrings for `run_cpm` (link type, date convention, errors) and `schedule_health_score`
  (components, and that the weights are assumptions).
- The erosion threshold comment now says "at or beyond", which is what the code does.
- Corrected a test docstring that described the opposite activity changing.
- `apply_chrome()`'s docstring no longer says it sets gridlines, and the `chart_style.py` header no
  longer gives an out-of-date repo count. The chart core test pins the new fingerprint.
- Tidied punctuation in comments and docstrings.

## [1.2.2] - 2026-11-23

Bug-fix release. Every number on the sample data is unchanged. The one visible difference: rows tied
on float erosion now keep their CSV order, so the tied 0-day rows in the Top Float Erosion table
(console and `assets/report.md`) and the bars in the float-erosion chart appear in a different order.

### Fixed

- `run_cpm` rejects a blank (NaN) or negative duration with an error that names the activity and
  the column. Before, a blank crashed with "cannot convert float NaN to integer" and a negative
  duration silently put the finish before the start.
- A predecessor id that is not in the activity list raises "Unknown predecessor id 'X' on activity
  'Y'" instead of "Cycle detected". The cycle error now lists the activities on or behind the cycle.
- The float-erosion chart drew two activities with the same name as a single bar. Bars are now
  placed by position and labelled by name.
- The critical path and top float erosion lists, and the float-erosion chart, use a stable sort, so
  tied rows come out in the same order on every run and pandas version.

### Added

- Tests for each fix above. `test_cycles_self_loops_and_unknown_ids_raise` in
  `tests/test_cpm_order.py` is split in two: cycles and self-loops still expect "Cycle detected",
  and unknown ids expect the new message.

## [1.2.1] - 2026-11-12

Maintenance release. The tool's output is unchanged.

### Changed

- `pytest>=9.0.3` in `requirements-dev.txt` (was `>=7.0`).
- CI runs the tests on Python 3.11, 3.12, 3.13 and 3.14 (was 3.11 and 3.12).
- CI actions are updated (checkout v7.0.1, setup-python v7.1.0, codecov-action v7.1.1) and pinned
  to commit SHAs, not tags.
- README: the list of related repos is the same in all eight repos now. It names the six toolkit
  tools, then the two data center practice models separately.
- README: long dashes replaced with plain punctuation.
- `.gitignore` also covers `.env` files, ruff and coverage caches, build output and editor folders.

## [1.2.0] - 2026-09-28

Performance at larger sizes. Output is unchanged: the console report and report.md are byte-identical to the previous release on the sample data and on generated inputs, and every chart renders pixel-identical on the sample data, so no committed image changed. The only visible difference is on inputs larger than a chart's cap, where the chart now shows a subset and says so in its title.

### Added

- `benchmarks/size_test.py`, a hand-run size test: generates bigger inputs, runs the tool end to end
  and prints run time and peak memory. Not part of CI or the test suite.
- Measured size-test numbers in the README's Limitations section.
- Tests for the chart caps and for the CPM order against the previous implementation.

### Changed

- The CPM network is ordered in one pass (Kahn's algorithm) instead of rescanning every activity
  each round. Same order, same results; a test compares it against the old implementation. 20,000
  activities now take seconds instead of most of a minute.
- Both charts show at most 30 activities: the least float on the Gantt, the most float lost on the
  erosion chart. The Gantt is drawn in two calls instead of two per activity. A full run on 5,000
  generated activities went from about 11 minutes to about 4 seconds.

## [1.1.0] - 2026-09-28

Checks and tests only. The tool's output is unchanged.

### Added

- A test that runs `analyzer.py` end to end on the sample data and checks the README's Result block against what it actually prints, so the README can't drift from the code.
- A check that the committed `assets/report.md` is exactly what the script regenerates.
- Regression tests for the code-review fixes already in 1.0.0: duplicate activity IDs counted once, fractional durations rounded rather than truncated, the slip component capped at 50, blank percent-complete handled, and status matching that ignores case and spacing.
- A test that pins the chart colors and styling shared across all six toolkit repos.
- ruff linting, run locally from `ruff.toml` and as its own CI job.
- CI now tests on Python 3.11 and 3.12, matching the "Python 3.11+" badge.
- `.gitattributes` keeps line endings consistent (LF) on every OS.

### Fixed

- `src/chart_style.py` was missing `SERIES_1`, one of the colors every toolkit repo is meant to share. No change to this repo's charts.

## [1.0.0] - 2026-09-13

First tagged release, marking the state of the repo before this changelog started. Baseline vs. current schedule through a CPM forward/backward pass, float erosion, and a three-part Schedule Health Score, with charts and a markdown report. Includes the fixes from code review, a pytest suite and CI.

[1.2.4]: https://github.com/alexc-hue/schedule-health-analyzer/compare/v1.2.3...v1.2.4
[1.2.3]: https://github.com/alexc-hue/schedule-health-analyzer/compare/v1.2.2...v1.2.3
[1.2.2]: https://github.com/alexc-hue/schedule-health-analyzer/compare/v1.2.1...v1.2.2
[1.2.1]: https://github.com/alexc-hue/schedule-health-analyzer/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/alexc-hue/schedule-health-analyzer/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/alexc-hue/schedule-health-analyzer/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/alexc-hue/schedule-health-analyzer/releases/tag/v1.0.0
