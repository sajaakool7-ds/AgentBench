# AgentBench Lab — Phase 6
    pip install pydantic pandas pytest
    PYTHONPATH=. python scripts/build_benchmark.py
    PYTHONPATH=. python scripts/run_demo.py   # SYNTHETIC data only
    python -m pytest

## Architecture
Streamlit UI -> FastAPI -> services (runner, evaluator, statistics) -> PostgreSQL.
The UI talks only to the API, so React can replace it. API keys stay server-side, in env vars.

## Planned statistics rules
The task is the unit of analysis: average repetitions per task before paired tests,
so repeats are not counted as independent samples.

## Data
Palmer Penguins (Horst, Hill, Gorman), CC0.

## Phase 2 (mock only)
    PYTHONPATH=. python scripts/run_mock.py
Results go to a JSONL audit log. PostgreSQL storage is not implemented yet.

## Phase 3
    PYTHONPATH=. python scripts/evaluate.py mock_run_<id>.jsonl
Answers must follow the requested format exactly; extra words count as wrong.

## Phase 4
    PYTHONPATH=. python scripts/analyze.py mock_run_<id>.scores.json
Differences are a minus b. 10 tasks and 0.05 practical threshold are adjustable conventions.
ANOVA is not implemented.

## Phase 5
    pip install -r requirements.txt
    streamlit run app/dashboard.py
The dashboard reads run logs directly; the FastAPI layer is not built yet.

## Phase 6 — History, reproducibility and reports

Run a new mock experiment from the project directory.

```bash
PYTHONPATH=. python scripts/run_mock.py
log=$(ls -t mock_run_*.jsonl | head -n 1)
PYTHONPATH=. python scripts/report.py "$log"
PYTHONPATH=. python scripts/reproduce.py "$log"
PYTHONPATH=. python -m pytest
```

Open the dashboard with `python -m streamlit run app/dashboard.py`. The History tab offers configuration comparison, CSV and Markdown downloads, and replay for new runs.

New logs record input hashes, a source fingerprint, Python and package versions, the mock provider settings and a parent experiment ID for replays. Replay refuses changed inputs or recorded environment versions. Wall-clock timings and experiment IDs naturally differ. Legacy logs remain viewable and exportable, but cannot be replayed reliably without a manifest. Reports for legacy logs are evaluated against the current benchmark files.

This is a local, mock-only MVP. PostgreSQL persistence, FastAPI, real model integrations and pausing or resuming running jobs remain unimplemented. Reports are Markdown and dashboard plots are interactive.
