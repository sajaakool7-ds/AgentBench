import asyncio, json
from agentbench.providers.mock_openai import MockOpenAI
from agentbench.runner import run_experiment
from agentbench.schemas import *

def go(tmp_path, name, **mock):
    cfg = ExperimentConfig(name="t", research_question="t", seed=1, repetitions=2, task_ids=["t1"],
        models=[ModelConfig(id="m", provider="mock-openai", model_identifier="mock")],
        agents=[AgentConfig(id=i, model_config_id="m", system_prompt=i, prompt_version="1",
                            timeout_s=0.05, max_tokens=50) for i in "ab"])
    task = Task(task_id="t1", description="q", dataset="d", difficulty="easy",
                method="exact", expected="SECRET", metrics=[])
    asyncio.run(run_experiment(cfg, {"t1": task}, {"d": "x\n1"}, MockOpenAI(**mock), tmp_path/name))
    text = (tmp_path/name).read_text()
    assert "SECRET" not in text
    return [json.loads(l) for l in text.splitlines()]

def test_success(tmp_path):
    rows = go(tmp_path, "ok")
    assert rows[-1]["status"] == "completed" and len(rows) == 6
    assert all(r["output_tokens"] <= 50 and r["is_synthetic"] for r in rows[1:-1])

def test_failures_are_recorded(tmp_path):
    for name, kw, status in [("e", {"error_rate": 1}, "error"), ("h", {"hang_rate": 1}, "timeout")]:
        runs = go(tmp_path, name, **kw)[1:-1]
        assert all(r["status"] == status and r["input_tokens"] is None for r in runs)

def test_repetitions_differ():
    async def twice():
        mock = MockOpenAI()
        call = dict(model="m", messages=[{"role": "user", "content": "q"}], max_tokens=500, params={})
        return [(await mock.complete(**call))["usage"] for _ in range(5)]
    assert len({u["completion_tokens"] for u in asyncio.run(twice())}) > 1
