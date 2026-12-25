import argparse
from pathlib import Path
from agentbench.reports import build_report

parser = argparse.ArgumentParser(description="Export an experiment research report")
parser.add_argument("log", type=Path)
parser.add_argument("--output", type=Path)
args = parser.parse_args()
out = args.output or args.log.with_suffix(".report.md")
out.write_text(build_report(args.log))
print("Wrote", out)
