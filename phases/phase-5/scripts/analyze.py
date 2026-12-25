import json, sys
from pathlib import Path
from agentbench.stats import analyze

rows = json.loads(Path(sys.argv[1]).read_text())
if any(r.get("is_synthetic") for r in rows):
    print("SYNTHETIC RESULTS")
print(json.dumps(analyze(rows), indent=2))
