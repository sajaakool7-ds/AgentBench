import asyncio
import os
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from agentbench.experiments import load_inputs, default_config
from agentbench.production.api import create_app
from agentbench.production.jobs import validate_job, cell_plan, execute_cell, process_one
from agentbench.production.store import PostgresStore, Conflict
from agentbench.schemas import ExperimentConfig


@pytest.fixture
def config():
    tasks, _, _ = load_inputs()
    cfg = default_config(tasks)
    return cfg.model_copy(update={"task_ids": [next(iter(tasks))], "repetitions": 1})


def test_plan_and_synthetic_cell(config):
    tasks, data, _ = load_inputs()
    assert cell_plan(config) == cell_plan(config)
    assert len(cell_plan(config)) == 2
    result = asyncio.run(execute_cell(config, cell_plan(config)[0], tasks, data))
    assert result["is_synthetic"]
    assert result["status"] in {"ok", "timeout", "error"}


def test_paid_jobs_require_explicit_authorization(config):
    models = [m.model_copy(update={"provider": "openai"}) for m in config.models]
    paid = config.model_copy(update={"models": models})
    with pytest.raises(ValueError, match="allow_paid"):
        validate_job(paid, False)
    assert validate_job(paid, True)["dataset_sha256"]


def test_api_contract(config):
    class Store:
        def ping(self):
            pass
        def create(self, cfg, hashes, paid):
            return {"id": str(uuid4()), "state": "queued", "total": len(cell_plan(cfg))}
        def get(self, job_id):
            return None
        def list(self):
            return []
        def action(self, job_id, action):
            raise Conflict("Invalid transition")
    client = TestClient(create_app(Store()))
    assert client.get("/health/ready").status_code == 200
    response = client.post("/experiments", json={"config": config.model_dump(mode="json")})
    assert response.status_code == 201
    assert response.json()["total"] == 2
    assert client.get(f"/experiments/{uuid4()}").status_code == 404
    assert client.post(f"/experiments/{uuid4()}/resume").status_code == 409


@pytest.fixture
def pg_store():
    dsn = os.environ.get("AGENTBENCH_TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("Set AGENTBENCH_TEST_DATABASE_URL for PostgreSQL integration tests")
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo
    schema = "test_" + uuid4().hex
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            store = PostgresStore(make_conninfo(dsn, options=f"-csearch_path={schema}"))
            store.initialize()
            yield store
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_postgres_checkpoint_lifecycle(pg_store, config):
    job = pg_store.create(config, validate_job(config, False), False)
    jid = job["id"]
    claim = pg_store.claim()
    assert claim["id"] == jid
    assert pg_store.action(jid, "pause")["requested"] == "pause"
    assert pg_store.finish_cell(jid, claim["lease_owner"], 0, {"status": "ok"})
    assert pg_store.get(jid)["state"] == "paused"
    assert not pg_store.finish_cell(jid, claim["lease_owner"], 0, {"status": "ok"})
    assert pg_store.action(jid, "resume")["state"] == "queued"
    assert process_one(pg_store)
    final = pg_store.get(jid)
    assert final["state"] == "completed"
    assert final["cursor"] == 2 and len(final["runs"]) == 2
    with pytest.raises(Conflict):
        pg_store.action(jid, "resume")


def test_postgres_cancel_queued(pg_store, config):
    job = pg_store.create(config, validate_job(config, False), False)
    assert pg_store.action(job["id"], "cancel")["state"] == "cancelled"
    assert pg_store.claim() is None
