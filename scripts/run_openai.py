import argparse
from agentbench.experiments import load_inputs
from agentbench.real_experiments import real_config, run_real

p = argparse.ArgumentParser(description="Run a paid OpenAI benchmark")
p.add_argument("--model-a", required=True, help="Model identifier for direct")
p.add_argument("--model-b", help="Model identifier for planner; defaults to model-a")
p.add_argument("--tasks", nargs="+", default=["PENG-001"])
p.add_argument("--repetitions", type=int, default=1)
p.add_argument("--max-tokens", type=int, default=1000)
p.add_argument("--confirm-cost", action="store_true", help="Allow paid API requests")
args = p.parse_args()
if not args.confirm_cost:
    p.error("Add --confirm-cost to authorize API charges")
try:
    tasks, _, _ = load_inputs()
    cfg = real_config(tasks, args.model_a, args.model_b or args.model_a, args.tasks, args.repetitions, max_tokens=args.max_tokens)
    print("Starting", len(cfg.agents) * len(cfg.task_ids) * cfg.repetitions, "paid API requests")
    print("Saved:", run_real(cfg, confirm_cost=True).name)
except (ValueError, ImportError) as exc:
    p.error(str(exc))
