"""SYNTHETIC demo runs. No model is called; numbers are random placeholders."""
import random
from .schemas import ExperimentConfig

def synthetic_runs(cfg: ExperimentConfig) -> list[dict]:
    rng = random.Random(cfg.seed)
    runs = []
    for task_id in cfg.task_ids:
        for rep in range(cfg.repetitions):
            order = [a.id for a in cfg.agents]
            rng.shuffle(order)  # avoid a fixed agent order
            for agent_id in order:
                status = rng.choices(["ok", "error", "timeout"], [90, 6, 4])[0]
                ok = status == "ok"
                runs.append({
                    "agent_id": agent_id, "task_id": task_id, "repetition": rep,
                    "status": status, "is_synthetic": True,
                    "raw_output": "[SYNTHETIC]" if ok else None,
                    "latency_s": round(rng.uniform(1, 9), 2),
                    "input_tokens": rng.randint(300, 900) if ok else None,
                    "output_tokens": rng.randint(50, 400) if ok else None,
                    "cost_usd": None,  # unknown is not zero
                })
    return runs
