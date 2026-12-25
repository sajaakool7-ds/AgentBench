# AgentBench Lab (Phase 1)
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
