# AgentBench Lab

A Python workbench for comparing AI agents on data-analysis tasks. It combines a reproducible benchmark, task-specific evaluation, paired statistical analysis and an interactive Streamlit dashboard.

The current implementation includes an offline mock provider and an opt-in OpenAI Responses API adapter. The six development snapshots are preserved in `phases/`.

## What it does

- Builds five benchmark tasks from the public Palmer Penguins dataset, with deterministic reference answers where appropriate and a human rubric for subjective work.
- Runs two agent configurations across matched tasks and repetitions, recording outputs, latency, token usage and failures.
- Evaluates exact, numeric and SQL responses and leaves subjective tasks for human review.
- Compares task-level averages using paired statistical tests, bootstrap intervals and multiple-comparison correction.
- Displays experiment history, agent comparisons, task details and a configurable leaderboard.
- Exports Markdown research reports and CSV results.

## Architecture

```mermaid
flowchart LR
  B[Benchmark and CSV] --> R[Experiment runner]
  C[Agent configurations] --> R
  R --> P[Mock or OpenAI provider]
  P --> L[JSONL experiment log]
  L --> E[Task evaluator]
  E --> S[Paired statistics]
  S --> D[Streamlit dashboard]
  L --> D
  D --> X[Markdown and CSV exports]
```

## Quick start

Use Python 3.13 or a compatible Python 3.11+ environment. From the repository root on macOS or Linux

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
PYTHONPATH=. python scripts/run_mock.py
log=$(ls -t mock_run_*.jsonl | head -n 1)
PYTHONPATH=. python scripts/evaluate.py "$log"
PYTHONPATH=. python scripts/analyze.py "${log%.jsonl}.scores.json"
PYTHONPATH=. python scripts/report.py "$log"
python -m streamlit run app/dashboard.py
```

Open the local URL printed by Streamlit. Mock mode requires no API key and incurs no API charges. Its placeholder answers are not evidence of model quality.

Run the test suite with `python -m pytest`. The tests regenerate benchmark and demo files in the working directory.

## OpenAI experiments

See [OpenAI setup](OPENAI_SETUP.md) for local key entry, model selection and the paid-run confirmation. The dashboard sends the public benchmark CSV to OpenAI only when a paid experiment is submitted. Choose model IDs available to your API project. A single task with one repetition makes two API requests.

Real runs record API-reported token usage. Dollar costs are currently unavailable. API charges are separate from ChatGPT subscriptions. The adapter has local mock-based tests; live API access requires your own valid key and billing.

## Development phases

Each snapshot has its own code and tests. Run it from its directory using its README and dependencies. Later features are available at the repository root.

| Phase | Focus |
|---|---|
| [1](phases/phase-1/) | Project contracts, benchmark and synthetic demo |
| [2](phases/phase-2/) | Mock execution and audit logs |
| [3](phases/phase-3/) | Task-specific evaluation |
| [4](phases/phase-4/) | Paired statistical analysis |
| [5](phases/phase-5/) | Interactive dashboard |
| [6](phases/phase-6/) | History, reproducibility manifests and reports |

The root also includes the optional OpenAI integration added after Phase 6.

## Durable API and PostgreSQL

The optional [service mode](PRODUCTION.md) adds a FastAPI API, PostgreSQL job persistence, a separate worker and dashboard controls for pause, resume and cancel. Docker Compose provides a local setup. The file-based mode above remains available.

## Scientific limitations

The task is the unit of analysis. Repetitions are averaged per task before paired comparisons. Five benchmark tasks provide limited statistical power, and the subjective task requires human review. Differences between prompts and models cannot be attributed to one factor when both change. Synthetic runs are clearly labeled.

New mock runs include input and environment fingerprints for replay. Legacy logs cannot be faithfully replayed without a manifest. Real model outputs and timing can vary. File-based runs use local JSONL. Durable service mode stores jobs and cells in PostgreSQL. Public deployment, user authentication and automatic replay of paid runs remain outside the current scope.

## Dataset

The included `data/penguins.csv` is derived from [Palmer Penguins](https://github.com/allisonhorst/palmerpenguins), by Horst, Hill and Gorman, distributed under CC0. Benchmark metadata records the dataset hash.

## Repository layout

```text
agentbench/       Runner, providers, evaluation and statistics
app/              Streamlit dashboard
benchmarks/       Task definitions and reference answers
data/             Public benchmark CSV
db/               Original PostgreSQL schema design
scripts/          Command-line entry points
tests/            Pytest suite
phases/           Six development snapshots
```

Local experiment logs and generated reports are excluded from version control by default. Review any results you choose to publish.
