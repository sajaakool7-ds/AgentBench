"""Explicitly opt-in paid experiments using the OpenAI provider."""
import asyncio
import os
import time
from .experiments import ROOT, load_inputs, environment
from .schemas import ExperimentConfig, ModelConfig, AgentConfig
from .providers.openai_real import run_with_openai


def real_config(tasks, model_a, model_b, task_ids, repetitions=1, seed=42, max_tokens=1000, timeout_s=120):
    if not model_a.strip() or not model_b.strip():
        raise ValueError("Enter both OpenAI model identifiers")
    if max_tokens < 1 or timeout_s <= 0:
        raise ValueError("Token and time budgets must be positive")
    if any(t not in tasks for t in task_ids):
        raise ValueError("Unknown task ID")
    return ExperimentConfig(
        name="OpenAI comparison", research_question="How do direct and planner prompts compare?",
        models=[ModelConfig(id="model_a", provider="openai", model_identifier=model_a.strip()),
                ModelConfig(id="model_b", provider="openai", model_identifier=model_b.strip())],
        agents=[AgentConfig(id="direct", model_config_id="model_a", system_prompt="Answer directly.",
                            prompt_version="1", timeout_s=timeout_s, max_tokens=max_tokens),
                AgentConfig(id="planner", model_config_id="model_b",
                            system_prompt="Think through the task carefully, then provide the requested answer only.",
                            prompt_version="1", timeout_s=timeout_s, max_tokens=max_tokens)],
        task_ids=task_ids, repetitions=repetitions, seed=seed)


def run_real(config, root=ROOT, *, confirm_cost=False):
    if not confirm_cost:
        raise ValueError("Explicit confirmation of possible API charges is required")
    if not os.environ.get("OPENAI_API_KEY"):
        raise ValueError("OPENAI_API_KEY is not set")
    if any(m.provider != "openai" for m in config.models):
        raise ValueError("Only OpenAI models are supported in this runner")
    tasks, datasets, hashes = load_inputs(root)
    if any(t not in tasks for t in config.task_ids):
        raise ValueError("Unknown task ID")
    out = root / f"real_run_{time.time_ns()}.jsonl"
    metadata = {"schema_version": 1, **hashes, **environment(),
                "provider": {"kind": "openai-responses"}, "replay_supported": False}
    asyncio.run(run_with_openai(config, tasks, datasets, out, metadata))
    return out
