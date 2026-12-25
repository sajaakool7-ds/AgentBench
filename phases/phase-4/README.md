# AgentBench Lab — Phase 4

Phase 4 adds statistical analysis to the Phase 3 benchmark, mock runner and evaluator. All included demo runs are synthetic. No model API is called.

## Run on macOS

Open Terminal in this folder. Install dependencies with `python -m pip install -r requirements.txt`. Then run

```bash
PYTHONPATH=. python scripts/run_mock.py
log=$(ls -t mock_run_*.jsonl | head -n 1)
PYTHONPATH=. python scripts/evaluate.py "$log"
PYTHONPATH=. python scripts/analyze.py "${log%.jsonl}.scores.json"
PYTHONPATH=. python -m pytest
```

The evaluator writes a scores JSON file beside the run log. The analyzer prints a JSON report. Tests regenerate demo and benchmark files in the project directory.

## Analysis

The unit of analysis is the task. Repetitions are averaged within each agent and task. Tasks without scores for every agent are excluded. Positive differences mean agent A scored higher than B.

The report includes descriptive statistics, task bootstrap 95% intervals, paired t and Wilcoxon tests, Cohen's dz, Holm-adjusted pairwise Wilcoxon p-values, exact McNemar tests for binary task means, and descriptive breakdowns by difficulty. Repeated-measures ANOVA is reported for three or more agents with at least three complete tasks. Its uncorrected F test assumes sphericity and independent tasks.

The default minimum of ten tasks and practical difference of 0.05 are conventions. Small samples, selection of complete tasks, tied scores, non-independent tasks and untested assumptions limit inference. Only Wilcoxon p-values receive multiplicity correction. The mock provider returns placeholder text, so zero scores do not establish real agent performance. Human-rubric tasks remain unscored.

## Files added in Phase 4

- `agentbench/stats.py` — statistical calculations
- `scripts/analyze.py` — command-line report
- `tests/test_stats.py` — statistical regression tests
- `requirements.txt` — dependencies

The existing Phase 3 runner and evaluator are included. Dashboard, persistent experiment history and report export are future phases.
