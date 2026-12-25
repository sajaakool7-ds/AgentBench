import json, sys
from pathlib import Path
from agentbench.evaluate import evaluate, summarize
from agentbench.schemas import Task

root = Path(__file__).parents[1]
bench = json.loads((root / "benchmarks/penguins_v1.json").read_text())
tasks = {t["task_id"]: Task(**t) for t in bench["tasks"]}
log = Path(sys.argv[1])
results = evaluate(log, tasks, {"penguins": (root / "data/penguins.csv").read_text()})
log.with_suffix(".scores.json").write_text(json.dumps(results, indent=2))
if any(r["is_synthetic"] for r in results):
    print("SYNTHETIC RESULTS")
print(json.dumps(summarize(results), indent=2))
