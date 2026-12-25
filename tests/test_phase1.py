import json, subprocess, sys, os
from pathlib import Path
import pytest
from agentbench.schemas import Task

root = Path(__file__).parents[1]

def run(script):
    subprocess.run([sys.executable, root/"scripts"/script], check=True,
                   env={**os.environ, "PYTHONPATH": str(root)})

def test_benchmark_and_demo():
    run("build_benchmark.py"); run("run_demo.py")
    first = (root/"demo_results.json").read_text()
    run("run_demo.py")
    assert first == (root/"demo_results.json").read_text()  # reproducible
    d = json.loads(first)
    keys = {(r["agent_id"], r["task_id"], r["repetition"]) for r in d["runs"]}
    assert len(keys) == len(d["runs"]) == 30                 # fully paired
    assert all(r["is_synthetic"] and r["cost_usd"] is None for r in d["runs"])

def test_rejects_task_without_ground_truth():
    with pytest.raises(ValueError):
        Task(task_id="x", description="x", dataset="x", difficulty="easy",
             method="exact", metrics=[])
