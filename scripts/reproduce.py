import argparse
from pathlib import Path
from agentbench.experiments import replay

parser = argparse.ArgumentParser(description="Replay a recorded mock experiment")
parser.add_argument("log", type=Path)
args = parser.parse_args()
try:
    print("SYNTHETIC replay:", replay(args.log).name)
except ValueError as exc:
    parser.error(str(exc))
