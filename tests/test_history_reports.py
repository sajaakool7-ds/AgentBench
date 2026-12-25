import json
import shutil
from pathlib import Path
import pytest
from agentbench.experiments import ROOT, default_config, load_inputs, read_log, replay, run_mock
from agentbench.reports import build_report


@pytest.fixture
def project(tmp_path):
    for folder in ("benchmarks", "data"):
        shutil.copytree(ROOT / folder, tmp_path / folder)
    return tmp_path


def test_replay_preserves_config_and_links_parent(project):
    tasks, _, _ = load_inputs(project)
    cfg = default_config(tasks).model_copy(update={"task_ids": [next(iter(tasks))], "repetitions": 1})
    spec = {"kind": "mock-openai", "seed": 42, "error_rate": 0, "hang_rate": 0}
    first = run_mock(project, cfg, spec)
    second = replay(first, project)
    a, b = read_log(first), read_log(second)
    assert a[0]["config_hash"] == b[0]["config_hash"]
    assert b[0]["reproducibility"]["parent_experiment_id"] == a[0]["experiment_id"]
    strip = lambda rows: [(r["agent_id"], r["status"], r["raw_output"])
                          for r in rows if r["event"] == "run"]
    assert strip(a) == strip(b)
    assert a[0]["experiment_id"] != b[0]["experiment_id"]


def test_replay_refuses_changed_data(project):
    tasks, _, _ = load_inputs(project)
    cfg = default_config(tasks).model_copy(update={"task_ids": [next(iter(tasks))], "repetitions": 1})
    log = run_mock(project, cfg, {"kind": "mock-openai", "seed": 1, "error_rate": 0, "hang_rate": 0})
    with (project / "data/penguins.csv").open("a") as f:
        f.write("\n")
    with pytest.raises(ValueError, match="dataset_sha256"):
        replay(log, project)


def test_report_is_labeled_and_contains_sections(project):
    tasks, _, _ = load_inputs(project)
    cfg = default_config(tasks).model_copy(update={"task_ids": [next(iter(tasks))], "repetitions": 1})
    log = run_mock(project, cfg, {"kind": "mock-openai", "seed": 1, "error_rate": 0, "hang_rate": 0})
    report = build_report(log, project)
    assert "Synthetic: True" in report
    for section in ("Research question", "Experimental design", "Statistical tests", "Limitations",
                    "Conclusions", "Reproducibility"):
        assert section in report


def test_legacy_log_cannot_replay(project):
    log = project / "legacy.jsonl"
    log.write_text(json.dumps({"event": "start", "is_synthetic": True}) + "\n")
    with pytest.raises(ValueError, match="Legacy"):
        replay(log, project)
