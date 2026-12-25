"""Runs paired agent/task/repetition cells and appends each result at once."""
import asyncio, json, random, time, uuid
from datetime import datetime, timezone
from .evaluate import FORMATS

async def run_experiment(cfg, tasks: dict, datasets: dict, provider, out_path, metadata=None):
    models = {m.id: m for m in cfg.models}
    agents = {a.id: a for a in cfg.agents}
    rng = random.Random(cfg.seed)
    experiment_id = str(uuid.uuid4())

    def log(f, **event):
        event.update(experiment_id=experiment_id, at=datetime.now(timezone.utc).isoformat(),
                     is_synthetic=provider.is_synthetic)
        f.write(json.dumps(event) + "\n")
        f.flush()

    with open(out_path, "x") as f:  # never overwrite an earlier audit log
        log(f, event="start", config_hash=cfg.digest(), config=cfg.model_dump(mode="json"),
            reproducibility=metadata)
        status = "incomplete"
        try:
            for task_id in cfg.task_ids:
                task = tasks[task_id]
                for rep in range(cfg.repetitions):
                    order = list(agents)
                    rng.shuffle(order)
                    for agent_id in order:
                        agent = agents[agent_id]
                        model = models[agent.model_config_id]
                        # The expected answer is deliberately never sent.
                        messages = [
                            {"role": "system", "content": agent.system_prompt},
                            {"role": "user", "content":
                             f"{task.description}\n{FORMATS[task.method]}\n\nCSV:\n{datasets[task.dataset]}"}]
                        run = dict(agent_id=agent_id, task_id=task_id, task_version=task.version,
                                   repetition=rep, model_identifier=model.model_identifier,
                                   status="ok", raw_output=None, error=None, finish_reason=None,
                                   input_tokens=None, output_tokens=None, cost_usd=None)
                        start = time.perf_counter()
                        try:
                            res = await asyncio.wait_for(provider.complete(
                                model=model.model_identifier, messages=messages,
                                max_tokens=agent.max_tokens, params=model.params), agent.timeout_s)
                            run.update(raw_output=res["choices"][0]["message"]["content"],
                                       finish_reason=res["choices"][0]["finish_reason"],
                                       input_tokens=res["usage"]["prompt_tokens"],
                                       output_tokens=res["usage"]["completion_tokens"],
                                       raw_response=res)
                        except TimeoutError:
                            run.update(status="timeout", error="exceeded timeout_s")
                        except Exception as e:
                            run.update(status="error", error=type(e).__name__)
                        run["latency_s"] = time.perf_counter() - start
                        log(f, event="run", **run)
            status = "completed"
        finally:
            log(f, event="end", status=status)
