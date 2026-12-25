"""Validated jobs and deterministic cell plans for the checkpoint worker."""
import asyncio
import hashlib
import json
import random
import os
from ..schemas import ExperimentConfig
from ..experiments import load_inputs, ROOT
from ..evaluate import FORMATS
from ..providers.mock_openai import MockOpenAI
from ..providers.openai_real import OpenAIProvider


def validate_job(config, allow_paid, root=ROOT):
    tasks, _, hashes = load_inputs(root)
    if any(t not in tasks for t in config.task_ids):
        raise ValueError("Unknown task ID")
    if len({m.id for m in config.models}) != len(config.models):
        raise ValueError("Duplicate model IDs")
    kinds = {m.provider for m in config.models}
    if len(kinds) != 1 or not kinds <= {"mock-openai", "openai"}:
        raise ValueError("Use one provider per job: mock-openai or openai")
    if "openai" in kinds and not allow_paid:
        raise ValueError("OpenAI jobs require explicit allow_paid=true")
    if len(config.agents) > 8 or config.repetitions > 20:
        raise ValueError("At most 8 agents and 20 repetitions per job")
    if any(a.timeout_s > 300 for a in config.agents):
        raise ValueError("Agent timeout must be at most 300 seconds")
    if any(a.tools for a in config.agents):
        raise ValueError("Tool execution is not supported by this worker")
    return hashes


def cell_plan(config):
    rng = random.Random(config.seed)
    cells = []
    for task_id in config.task_ids:
        for rep in range(config.repetitions):
            agents = [a.id for a in config.agents]
            rng.shuffle(agents)
            cells.extend((task_id, rep, a) for a in agents)
    return cells


async def execute_cell(config, cell, tasks, datasets):
    task_id, repetition, agent_id = cell
    task = tasks[task_id]
    agent = next(a for a in config.agents if a.id == agent_id)
    model = next(m for m in config.models if m.id == agent.model_config_id)
    messages = [{"role": "system", "content": agent.system_prompt},
                {"role": "user", "content": f"{task.description}\n{FORMATS[task.method]}\n\nCSV:\n{datasets[task.dataset]}"}]
    result = dict(task_id=task_id, task_version=task.version, repetition=repetition,
                  agent_id=agent_id, model_identifier=model.model_identifier, status="ok",
                  raw_output=None, error=None, finish_reason=None, input_tokens=None,
                  output_tokens=None, cost_usd=None, is_synthetic=model.provider == "mock-openai")
    async def complete():
        if model.provider == "mock-openai":
            seed = int.from_bytes(hashlib.sha256(json.dumps([config.seed, *cell]).encode()).digest()[:8], "big")
            provider = MockOpenAI(seed=seed, error_rate=.1, hang_rate=.1)
            return await provider.complete(model=model.model_identifier, messages=messages,
                                           max_tokens=agent.max_tokens, params=model.params)
        if not os.environ.get("OPENAI_API_KEY"):
            raise ValueError("OPENAI_API_KEY is not set")
        from openai import AsyncOpenAI
        async with AsyncOpenAI(max_retries=0) as client:
            return await OpenAIProvider(client).complete(model=model.model_identifier, messages=messages,
                                                        max_tokens=agent.max_tokens, params=model.params)
    import time
    start = time.perf_counter()
    try:
        response = await asyncio.wait_for(complete(), agent.timeout_s)
        result.update(raw_output=response["choices"][0]["message"]["content"],
                      finish_reason=response["choices"][0]["finish_reason"],
                      input_tokens=response["usage"]["prompt_tokens"],
                      output_tokens=response["usage"]["completion_tokens"])
    except TimeoutError:
        result.update(status="timeout", error="exceeded timeout_s")
    except Exception as exc:
        result.update(status="error", error=type(exc).__name__)
    result["latency_s"] = time.perf_counter() - start
    return result


def process_one(store, root=ROOT):
    job = store.claim()
    if not job:
        return False
    owner = job["lease_owner"]
    try:
        config = ExperimentConfig(**job["config"])
        hashes = validate_job(config, job["paid_authorized"], root)
        tasks, datasets, current = load_inputs(root)
        if hashes != job["input_hashes"] or current != job["input_hashes"] or config.digest() != job["config_hash"]:
            raise ValueError("Inputs or configuration changed")
        if config.models[0].provider == "openai" and not os.environ.get("OPENAI_API_KEY"):
            raise ValueError("OPENAI_API_KEY is not set")
        cell = cell_plan(config)[job["cursor"]]
        result = asyncio.run(execute_cell(config, cell, tasks, datasets))
        store.finish_cell(job["id"], owner, job["cursor"], result)
    except Exception as exc:
        store.fail(job["id"], owner, type(exc).__name__)
    return True
