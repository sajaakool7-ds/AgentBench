import sys
from pathlib import Path
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from agentbench.dashboard_data import load, agent_table, weighted
from agentbench.stats import analyze

COLORS = ["#7AA2F7", "#E0AF68", "#73DACA", "#BB9AF7"]
st.set_page_config(page_title="AgentBench Lab", layout="wide")
st.title("AgentBench Lab")
from agentbench.experiments import load_inputs
from agentbench.real_experiments import real_config, run_real
import os

api_url = os.environ.get("AGENTBENCH_API_URL")
if api_url:
    from jobs_panel import render
    render(api_url)

with st.sidebar:
    st.subheader("New OpenAI experiment")
    st.caption("Paid API requests. The benchmark CSV is sent to OpenAI.")
    if not os.environ.get("OPENAI_API_KEY"):
        st.info("Set OPENAI_API_KEY in Terminal before launching Streamlit.")
    task_defs, _, _ = load_inputs(ROOT)
    with st.form("real_experiment"):
        model_a = st.text_input("Direct model ID")
        model_b = st.text_input("Planner model ID (optional)")
        selected_tasks = st.multiselect("Tasks", list(task_defs), default=[next(iter(task_defs))])
        repetitions = st.number_input("Repetitions", min_value=1, max_value=3, value=1)
        max_tokens = st.number_input("Output token budget per request", min_value=100, max_value=8000, value=1000, step=100)
        confirmed = st.checkbox("I authorize the API charges for these requests")
        submit = st.form_submit_button("Run paid experiment")
    st.caption(f"Requests: {2 * len(selected_tasks) * repetitions}. Each agent receives the full CSV.")
    if submit:
        try:
            if not confirmed or not selected_tasks:
                raise ValueError("Select tasks and confirm possible charges first.")
            cfg = real_config(task_defs, model_a, model_b or model_a, selected_tasks, int(repetitions), max_tokens=int(max_tokens))
            if api_url:
                from agentbench.production.client import submit
                import httpx
                try:
                    job = submit(api_url, cfg, allow_paid=confirmed)
                except httpx.HTTPError as exc:
                    raise ValueError("Could not submit the durable job") from exc
                st.success(f"Queued {job['id']}. See Durable experiments.")
            else:
                with st.spinner("Running OpenAI experiment..."):
                    new_log = run_real(cfg, ROOT, confirm_cost=confirmed)
                st.success(f"Saved {new_log.name}.")
        except (ValueError, ImportError, OSError) as exc:
            st.error(str(exc))

tasks, experiments, broken = load(ROOT)
for name, error in broken.items():
    st.error(f"Could not read {name} ({error}).")
if not experiments:
    st.info("No runs yet. Run: PYTHONPATH=. python scripts/run_mock.py")
    st.stop()

name = st.sidebar.selectbox("Experiment", list(experiments))
exp = experiments[name]
runs, table = exp["runs"], agent_table(exp["runs"])
if runs.is_synthetic.any():
    st.warning("Synthetic data from a mock provider. It says nothing about real models.")
if exp["status"] != "completed":
    st.error("This experiment is incomplete.")

def chart(fig):
    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig)

overview, compare, details, statistics, board, history = st.tabs(
    ["Overview", "Comparison", "Details", "Statistics", "Leaderboard", "History"])

with overview:
    c = st.columns(5)
    c[0].metric("Experiments", len(experiments))
    c[1].metric("Tasks in this run", runs.task_id.nunique())
    c[2].metric("Agents", len(table))
    mean = table.success_rate.mean()
    c[3].metric("Mean success", "—" if mean != mean else f"{mean:.0%}")
    cost = runs.cost_usd.dropna()
    c[4].metric("Mean cost per run", f"${cost.mean():.4f}" if len(cost) else "—")

with compare:
    st.dataframe(table)
    flat = table.rename_axis("agent").reset_index()
    for col, metric in zip(st.columns(2), ["success_rate", "mean_latency_s"]):
        with col:
            chart(px.bar(flat, x="agent", y=metric, color="agent", color_discrete_sequence=COLORS))
    chart(px.scatter(flat, x="mean_latency_s", y="success_rate", color="agent",
                     title="Latency and success", color_discrete_sequence=COLORS))
    if flat.cost_usd.notna().any():
        chart(px.scatter(flat, x="cost_usd", y="success_rate", color="agent"))
    else:
        st.caption("Cost and success chart hidden: no cost was recorded.")

with details:
    task_id = st.selectbox("Task", sorted(runs.task_id.unique()))
    st.write(tasks[task_id].description)
    st.dataframe(runs[runs.task_id == task_id][["agent_id", "repetition", "status", "score",
                 "detail", "raw_output", "latency_s", "error"]], hide_index=True)
    st.subheader("Failures by type")
    st.dataframe(runs.groupby(["agent_id", "status"]).size().unstack(fill_value=0))
    st.caption("Step-by-step execution traces are not collected yet.")

with statistics:
    try:
        results = analyze(runs.to_dict("records"), seed=exp["start"]["config"]["seed"])
        for r in results:
            st.subheader(f"{r['agent_a']} minus {r['agent_b']}")
            st.info(r["conclusion"])
            low, high = r["ci95_bootstrap"]
            st.write(f"Mean difference {r['mean_diff']:.3f}, 95% bootstrap CI "
                     f"[{low:.3f}, {high:.3f}], {r['n_tasks']} paired tasks.")
            chart(px.bar(x=list(r["differences"]), y=list(r["differences"].values()),
                         labels={"x": "task", "y": "difference"}))
            st.json({k: v for k, v in r.items() if k.startswith(("p_", "cohens"))})
    except ValueError as e:
        st.info(f"Analysis unavailable: {e}")

with board:
    weights = {k: st.slider(f"{k.title()} weight", 0.0, 1.0, v)
               for k, v in [("success", 1.0), ("latency", 0.0), ("tokens", 0.0)]}
    ranking = weighted(table, weights)
    if ranking is None:
        st.info("Set at least one weight above zero.")
    else:
        st.dataframe(ranking.rename("weighted_score"))
        st.caption("The order depends on your weights and does not show statistical superiority.")

with history:
    st.dataframe([{"log": n, "status": e["status"], "started": e["start"]["at"],
                   "config_hash": e["start"]["config_hash"][:12]}
                  for n, e in experiments.items()], hide_index=True)
    st.json(exp["start"]["config"], expanded=False)
    st.download_button("Download results CSV", runs.drop(columns="raw_response", errors="ignore")
                       .to_csv(index=False), f"{Path(name).stem}.csv")

    from agentbench.experiments import replay
    from agentbench.reports import build_report
    st.subheader("Research report")
    try:
        report = build_report(ROOT / name, ROOT)
        st.download_button("Download research report (Markdown)", report,
                           f"{Path(name).stem}.report.md", mime="text/markdown")
    except (ValueError, KeyError, OSError) as exc:
        st.warning(f"Report unavailable: {exc}")

    st.subheader("Reproduce experiment")
    if not exp["start"].get("is_synthetic"):
        st.info("Real API calls are not replayed automatically. Start a new paid experiment explicitly.")
    elif exp["start"].get("reproducibility"):
        if st.button("Replay this mock experiment"):
            try:
                new_log = replay(ROOT / name, ROOT)
                st.success(f"Created {new_log.name}. Refresh the experiment list.")
            except (ValueError, KeyError, OSError) as exc:
                st.error(str(exc))
    else:
        st.info("Legacy log: no environment manifest was recorded. Run a new mock experiment to enable replay.")

    st.subheader("Compare configurations")
    if len(experiments) >= 2:
        names = list(experiments)
        left = st.selectbox("First experiment", names, key="config_left")
        right = st.selectbox("Second experiment", names, index=1, key="config_right")
        import json
        import difflib
        a = json.dumps(experiments[left]["start"]["config"], indent=2, sort_keys=True).splitlines()
        b = json.dumps(experiments[right]["start"]["config"], indent=2, sort_keys=True).splitlines()
        diff = "\n".join(difflib.unified_diff(a, b, fromfile=left, tofile=right, lineterm=""))
        st.code(diff or "Configurations are identical.", language="diff")
    else:
        st.info("Two experiments are needed to compare configurations.")
