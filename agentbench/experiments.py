"""Local experiment manifests and reproducible mock replay."""
import asyncio
import hashlib
import importlib.metadata
import json
import platform
import time
from pathlib import Path
from .providers.mock_openai import MockOpenAI
from .runner import run_experiment
from .schemas import ExperimentConfig, ModelConfig, AgentConfig, Task

PACKAGE = Path(__file__).resolve().parent
ROOT = PACKAGE.parent
MOCK_SPEC = {"kind": "mock-openai", "seed": 42, "error_rate": 0.1, "hang_rate": 0.1}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def load_inputs(root=ROOT):
    benchmark = (root / "benchmarks/penguins_v1.json").read_bytes()
    dataset = (root / "data/penguins.csv").read_bytes()
    tasks = {t["task_id"]: Task(**t) for t in json.loads(benchmark)["tasks"]}
    return tasks, {"penguins": dataset.decode("utf-8")}, {
        "benchmark_sha256": sha256(benchmark), "dataset_sha256": sha256(dataset)}


def environment():
    files = sorted(PACKAGE.rglob("*.py"))
    digest = sha256(b"".join(str(p.relative_to(PACKAGE)).encode() + b"\0" +
                            p.read_bytes() + b"\0" for p in files))
    versions = {name: importlib.metadata.version(name)
                for name in ("pydantic", "pandas", "numpy", "scipy", "statsmodels")}
    return {"code_sha256": digest, "python": platform.python_version(), "packages": versions}


def default_config(tasks):
    return ExperimentConfig(
        name="MOCK run", research_question="Does the runner record failures?",
        models=[ModelConfig(id="m", provider="mock-openai", model_identifier="mock-model")],
        agents=[AgentConfig(id=i, model_config_id="m", system_prompt=p, prompt_version="1",
                            timeout_s=0.2, max_tokens=150)
                for i, p in [("direct", "Answer."), ("planner", "Plan, then answer.")]],
        task_ids=list(tasks), repetitions=3, seed=42)


def read_log(path):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]
    if not rows or rows[0].get("event") != "start":
        raise ValueError("Log has no start event")
    return rows


def run_mock(root=ROOT, config=None, spec=None, parent_id=None):
    tasks, data, hashes = load_inputs(root)
    cfg = config or default_config(tasks)
    spec = dict(spec or MOCK_SPEC)
    if spec.get("kind") != "mock-openai":
        raise ValueError("Only mock-openai replay is supported")
    if any(t not in tasks for t in cfg.task_ids):
        raise ValueError("Configuration references unknown tasks")
    manifest = {"schema_version": 1, **hashes, **environment(),
                "provider": spec, "parent_experiment_id": parent_id}
    provider = MockOpenAI(seed=spec["seed"], error_rate=spec["error_rate"],
                          hang_rate=spec["hang_rate"])
    out = root / f"mock_run_{time.time_ns()}.jsonl"
    asyncio.run(run_experiment(cfg, tasks, data, provider, out, metadata=manifest))
    return out


def replay(path, root=ROOT):
    start = read_log(path)[0]
    manifest = start.get("reproducibility")
    if not start.get("is_synthetic") or not manifest or manifest.get("schema_version") != 1:
        raise ValueError("Legacy or non-mock log has no supported replay manifest")
    tasks, data, hashes = load_inputs(root)
    current = {**hashes, **environment()}
    changed = [key for key, value in current.items() if manifest.get(key) != value]
    if changed:
        raise ValueError("Replay inputs or environment changed: " + ", ".join(changed))
    cfg = ExperimentConfig(**start["config"])
    if cfg.digest() != start["config_hash"]:
        raise ValueError("Configuration hash does not match")
    return run_mock(root, cfg, manifest["provider"], start["experiment_id"])
