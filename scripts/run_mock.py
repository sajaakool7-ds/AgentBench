import json
from agentbench.experiments import run_mock, read_log

out = run_mock()
states = [r["status"] for r in read_log(out) if r["event"] == "run"]
print("SYNTHETIC", out.name, {s: states.count(s) for s in sorted(set(states))})
