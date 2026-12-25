"""FastAPI entry point for durable experiment jobs."""
from typing import Literal
from uuid import UUID
import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from ..schemas import ExperimentConfig
from .jobs import validate_job
from .store import PostgresStore, Conflict


class CreateJob(BaseModel):
    config: ExperimentConfig
    allow_paid: bool = False


def create_app(store=None):
    storage = store if store is not None else PostgresStore()
    app = FastAPI(title="AgentBench Lab API", version="1.0.0")

    @app.exception_handler(psycopg.OperationalError)
    async def database_unavailable(request: Request, exc):
        return JSONResponse(status_code=503, content={"detail": "Database unavailable"})

    @app.exception_handler(RuntimeError)
    async def configuration_error(request: Request, exc):
        return JSONResponse(status_code=503, content={"detail": "Database configuration unavailable"})

    @app.get("/health/live")
    def live():
        return {"status": "ok"}

    @app.get("/health/ready")
    def ready():
        storage.ping()
        return {"status": "ready"}

    @app.post("/experiments", status_code=201)
    def create(body: CreateJob):
        try:
            hashes = validate_job(body.config, body.allow_paid)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return storage.create(body.config, hashes, body.allow_paid)

    @app.get("/experiments")
    def list_jobs():
        return storage.list()

    @app.get("/experiments/{job_id}")
    def get_job(job_id: UUID):
        job = storage.get(job_id)
        if job is None:
            raise HTTPException(404, "Experiment not found")
        return job

    @app.post("/experiments/{job_id}/{action}")
    def transition(job_id: UUID, action: Literal["pause", "resume", "cancel"]):
        try:
            job = storage.action(job_id, action)
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc
        if job is None:
            raise HTTPException(404, "Experiment not found")
        return job

    return app


app = create_app()
