import argparse
import json
from pathlib import Path
from agentbench.stats import report

parser = argparse.ArgumentParser(description="Analyze paired task scores")
parser.add_argument("scores", type=Path)
args = parser.parse_args()
rows = json.loads(args.scores.read_text())
root = Path(__file__).resolve().parents[1]
bench = json.loads((root / "benchmarks/penguins_v1.json").read_text())
difficulty = {t["task_id"]: t["difficulty"] for t in bench["tasks"]}
print(json.dumps(report(rows, difficulty), indent=2, allow_nan=False))
