"""Load audit logs into tables. Nothing here invents values."""
import json
from pathlib import Path
import pandas as pd
from .evaluate import evaluate
from .schemas import Task

def load(root: Path):
    bench = json.loads((root / "benchmarks/penguins_v1.json").read_text())
    tasks = {t["task_id"]: Task(**t) for t in bench["tasks"]}
    data = {"penguins": (root / "data/penguins.csv").read_text()}
    experiments, broken = {}, {}
    for path in sorted([*root.glob("mock_run_*.jsonl"), *root.glob("real_run_*.jsonl")],
                       key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            rows = [json.loads(x) for x in path.read_text().splitlines()]
            runs = pd.DataFrame([r for r in rows if r["event"] == "run"])
            scores = pd.DataFrame(evaluate(path, tasks, data))
            runs = runs.merge(scores[["agent_id", "task_id", "repetition", "score", "detail"]],
                              on=["agent_id", "task_id", "repetition"])
            end = rows[-1]["status"] if rows[-1]["event"] == "end" else "incomplete"
            experiments[path.name] = {"start": rows[0], "status": end, "runs": runs}
        except Exception as e:  # show damaged logs instead of hiding them
            broken[path.name] = type(e).__name__
    return tasks, experiments, broken

def agent_table(runs):
    out = {}
    for agent, g in runs.groupby("agent_id"):
        by_task = g.dropna(subset=["score"]).groupby("task_id").score
        out[agent] = {
            "success_rate": by_task.mean().mean(),
            "mean_latency_s": g.latency_s.mean(), "median_latency_s": g.latency_s.median(),
            "p95_latency_s": g.latency_s.quantile(.95),
            "input_tokens": g.input_tokens.mean(), "output_tokens": g.output_tokens.mean(),
            "cost_usd": g.cost_usd.mean() if g.cost_usd.notna().any() else None,
            "error_rate": (g.status == "error").mean(),
            "timeout_rate": (g.status == "timeout").mean(),
            "score_sd_across_repeats": by_task.std().mean()}
    return pd.DataFrame(out).T.astype(float)

def weighted(table, weights):
    """Success is used as is; latency and tokens score best/value (1 = best)."""
    parts = pd.DataFrame({"success": table.success_rate,
        "latency": table.mean_latency_s.min() / table.mean_latency_s,
        "tokens": table.output_tokens.min() / table.output_tokens})
    total = sum(weights.values())
    if not total:
        return None
    return (sum(parts[k] * w for k, w in weights.items()) / total).sort_values(ascending=False)
