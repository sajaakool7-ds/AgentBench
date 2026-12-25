"""PostgreSQL persistence and cooperative job transitions."""
import os
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


class Conflict(ValueError):
    pass


class PostgresStore:
    def __init__(self, dsn=None):
        self.dsn = dsn or os.environ.get("DATABASE_URL")

    def connect(self):
        if not self.dsn:
            raise RuntimeError("DATABASE_URL is required")
        return psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=5)

    def initialize(self):
        sql = Path(__file__).with_name("schema.sql").read_text()
        with self.connect() as conn:
            conn.execute(sql)

    def ping(self):
        with self.connect() as conn:
            conn.execute("SELECT 1 FROM lab_jobs LIMIT 1")

    def create(self, config, hashes, paid):
        job_id = uuid4()
        total = len(config.agents) * len(config.task_ids) * config.repetitions
        with self.connect() as conn:
            return conn.execute(
                """INSERT INTO lab_jobs(id,config,config_hash,input_hashes,paid_authorized,state,total)
                   VALUES (%s,%s,%s,%s,%s,'queued',%s) RETURNING *""",
                (job_id, Jsonb(config.model_dump(mode="json")), config.digest(), Jsonb(hashes), paid, total)
            ).fetchone()

    def list(self):
        with self.connect() as conn:
            return conn.execute("SELECT * FROM lab_jobs ORDER BY created_at DESC LIMIT 100").fetchall()

    def get(self, job_id):
        with self.connect() as conn:
            job = conn.execute("SELECT * FROM lab_jobs WHERE id=%s", (job_id,)).fetchone()
            if job:
                job["runs"] = [r["result"] for r in conn.execute(
                    "SELECT result FROM lab_job_runs WHERE job_id=%s ORDER BY cell_index", (job_id,))]
            return job

    def action(self, job_id, action):
        with self.connect() as conn:
            job = conn.execute("SELECT * FROM lab_jobs WHERE id=%s FOR UPDATE", (job_id,)).fetchone()
            if not job:
                return None
            state, requested = job["state"], job["requested"]
            if action == "resume" and state == "paused":
                state, requested = "queued", "none"
            elif action == "pause" and state == "queued":
                state, requested = "paused", "none"
            elif action == "pause" and state == "running" and requested == "none":
                requested = "pause"
            elif action == "cancel" and state in ("queued", "paused"):
                state, requested = "cancelled", "none"
            elif action == "cancel" and state == "running":
                requested = "cancel"
            else:
                raise Conflict(f"Cannot {action} a {state} job")
            return conn.execute(
                """UPDATE lab_jobs SET state=%s,requested=%s,updated_at=now()
                   WHERE id=%s RETURNING *""", (state, requested, job_id)).fetchone()

    def claim(self):
        owner = uuid4()
        with self.connect() as conn:
            job = conn.execute(
                """SELECT * FROM lab_jobs WHERE state='queued'
                   OR (state='running' AND lease_until < now())
                   ORDER BY created_at FOR UPDATE SKIP LOCKED LIMIT 1""").fetchone()
            if not job:
                return None
            if job["requested"] != "none":
                state = "cancelled" if job["requested"] == "cancel" else "paused"
                conn.execute("""UPDATE lab_jobs SET state=%s,requested='none',
                    lease_owner=NULL,lease_until=NULL,updated_at=now() WHERE id=%s""", (state, job["id"]))
                return None
            return conn.execute(
                """UPDATE lab_jobs SET state='running',lease_owner=%s,
                   lease_until=now()+interval '10 minutes',updated_at=now()
                   WHERE id=%s RETURNING *""", (owner, job["id"])).fetchone()

    def finish_cell(self, job_id, owner, index, result):
        with self.connect() as conn:
            job = conn.execute("SELECT * FROM lab_jobs WHERE id=%s FOR UPDATE", (job_id,)).fetchone()
            if not job or job["state"] != "running" or job["lease_owner"] != owner or job["cursor"] != index:
                return False
            conn.execute("INSERT INTO lab_job_runs(job_id,cell_index,result) VALUES (%s,%s,%s)",
                         (job_id, index, Jsonb(result)))
            cursor = index + 1
            state = ("cancelled" if job["requested"] == "cancel" else
                     "completed" if cursor >= job["total"] else
                     "paused" if job["requested"] == "pause" else "queued")
            conn.execute("""UPDATE lab_jobs SET cursor=%s,state=%s,requested='none',
                lease_owner=NULL,lease_until=NULL,updated_at=now() WHERE id=%s""",
                         (cursor, state, job_id))
            return True

    def fail(self, job_id, owner, reason):
        with self.connect() as conn:
            conn.execute("""UPDATE lab_jobs SET state='failed',error=%s,lease_owner=NULL,
                lease_until=NULL,updated_at=now() WHERE id=%s AND lease_owner=%s AND state='running'""",
                         (reason, job_id, owner))
