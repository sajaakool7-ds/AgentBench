"""Research-style Markdown reports built from recorded results."""
import json
import math
from pathlib import Path
import pandas as pd
from .dashboard_data import agent_table
from .evaluate import evaluate
from .experiments import ROOT, load_inputs, read_log
from .stats import analyze


def fmt(value):
    if value is None or (isinstance(value, (float, int)) and not math.isfinite(value)):
        return "N/A"
    return f"{value:.4f}" if isinstance(value, (float, int)) else str(value).replace("|", "\\|")


def build_report(path, root=ROOT):
    path = Path(path)
    rows = read_log(path)
    start = rows[0]
    cfg = start["config"]
    tasks, datasets, _ = load_inputs(root)
    scores = evaluate(path, tasks, datasets)
    runs = pd.DataFrame([r for r in rows if r["event"] == "run"])
    status = rows[-1].get("status", "incomplete") if rows[-1]["event"] == "end" else "incomplete"
    lines = ["# AgentBench Lab research report", "",
             f"Experiment: {start['experiment_id']}", f"Status: {status}",
             f"Synthetic: {bool(start.get('is_synthetic'))}", "",
             "## Research question", cfg["research_question"], "",
             "## Experimental design", f"Repetitions per task: {cfg['repetitions']}",
             f"Seed: {cfg['seed']}", f"Config hash: {start['config_hash']}",
             "Agent and task order are paired within each repetition.", "",
             "## Dataset and tasks"]
    for task_id in cfg["task_ids"]:
        t = tasks.get(task_id)
        lines.append(f"- {task_id}: {t.dataset}, {t.difficulty}, {t.method}" if t else
                     f"- {task_id}: unavailable")
    lines += ["", "## Agent configurations", "```json",
              json.dumps({"models": cfg["models"], "agents": cfg["agents"]}, indent=2),
              "```", "", "## Evaluation metrics",
              "Success uses task-specific deterministic checks. Human rubric scores remain unscored.",
              "", "## Descriptive statistics"]
    if len(runs) and scores:
        frame = runs.merge(pd.DataFrame(scores)[["agent_id", "task_id", "repetition", "score"]],
                           on=["agent_id", "task_id", "repetition"], how="left")
        table = agent_table(frame)
        lines += ["| Agent | Success | Mean latency (s) | P95 latency (s) | Cost (USD/run) | Error rate | Timeout rate |",
                  "|---|---:|---:|---:|---:|---:|---:|"]
        for agent, r in table.iterrows():
            lines.append("| " + " | ".join(fmt(v) for v in [agent, r.success_rate, r.mean_latency_s,
                         r.p95_latency_s, r.cost_usd, r.error_rate, r.timeout_rate]) + " |")
    else:
        lines.append("No completed runs available.")
    lines += ["", "## Statistical tests"]
    comparisons = analyze(scores, seed=cfg["seed"]) if scores else []
    if not comparisons:
        lines.append("Insufficient paired tasks for comparison.")
    for c in comparisons:
        lines += [f"### {c['agent_a']} minus {c['agent_b']}",
                  f"Paired tasks: {c['n_tasks']}", f"Mean difference: {fmt(c['mean_diff'])}",
                  f"95% bootstrap CI: {c['ci95_bootstrap']}",
                  f"Wilcoxon p: {fmt(c.get('p_wilcoxon'))}; Holm-adjusted p: {fmt(c.get('p_wilcoxon_holm'))}",
                  f"Paired t-test p: {fmt(c.get('p_ttest'))}; McNemar p: {fmt(c.get('p_mcnemar'))}",
                  f"Cohen's dz: {fmt(c.get('cohens_dz'))}", ""]
    lines += ["## Results and visualizations",
              "Interactive task-level plots are available in the dashboard. The table above summarizes recorded runs.",
              "", "## Limitations",
              "Repetitions are averaged by task. Small samples have low power. Only Wilcoxon p-values are Holm-adjusted.",
              "Bootstrap intervals may be unstable with few tasks. Unknown costs remain unavailable.",
              "Synthetic results cannot establish real model performance." if start.get("is_synthetic") else
              "Check test assumptions and missing outcomes before drawing conclusions.",
              "", "## Conclusions"]
    lines.extend(f"- {c['agent_a']} vs {c['agent_b']}: {c['conclusion']}" for c in comparisons)
    if not comparisons:
        lines.append("No statistical conclusion available.")
    lines += ["", "## Reproducibility", f"Source log: {path.name}",
              "```json", json.dumps(start.get("reproducibility"), indent=2), "```"]
    return "\n".join(lines) + "\n"
