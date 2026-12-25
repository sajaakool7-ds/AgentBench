import asyncio, json, time
from pathlib import Path
from agentbench.providers.mock_openai import MockOpenAI
from agentbench.runner import run_experiment
from agentbench.schemas import *

root = Path(__file__).parents[1]
bench = json.loads((root / "benchmarks/penguins_v1.json").read_text())
tasks = {t["task_id"]: Task(**t) for t in bench["tasks"]}
cfg = ExperimentConfig(
    name="MOCK run", research_question="Does the runner record failures?",
    models=[ModelConfig(id="m", provider="mock-openai", model_identifier="mock-model")],
    agents=[AgentConfig(id=i, model_config_id="m", system_prompt=p, prompt_version="1",
                        timeout_s=0.2, max_tokens=150)
            for i, p in [("direct", "Answer."), ("planner", "Plan, then answer.")]],
    task_ids=list(tasks), repetitions=3, seed=42)
out = root / f"mock_run_{time.time_ns()}.jsonl"
asyncio.run(run_experiment(cfg, tasks, {"penguins": (root / "data/penguins.csv").read_text()},
                           MockOpenAI(seed=42, error_rate=0.1, hang_rate=0.1), out))
rows = [json.loads(l) for l in out.read_text().splitlines()]
states = [r["status"] for r in rows if r["event"] == "run"]
print("SYNTHETIC", out.name, {s: states.count(s) for s in set(states)})
