import json
from pathlib import Path
from agentbench.demo import synthetic_runs
from agentbench.schemas import *

root = Path(__file__).parents[1]
bench = json.loads((root / "benchmarks/penguins_v1.json").read_text())
cfg = ExperimentConfig(
    name="SYNTHETIC demo", research_question="Does the pipeline record paired runs?",
    models=[ModelConfig(id="m", provider="demo", model_identifier="none")],
    agents=[AgentConfig(id=i, model_config_id="m", system_prompt=p, prompt_version="1",
                        timeout_s=30, max_tokens=1000)
            for i, p in [("direct", "Answer."), ("planner", "Plan, then answer.")]],
    task_ids=[t["task_id"] for t in bench["tasks"]], repetitions=3, seed=42)
out = {"is_synthetic": True, "config_hash": cfg.digest(),
       "config": cfg.model_dump(), "runs": synthetic_runs(cfg)}
(root / "demo_results.json").write_text(json.dumps(out, indent=2))
print(f"SYNTHETIC: wrote {len(out['runs'])} runs")
