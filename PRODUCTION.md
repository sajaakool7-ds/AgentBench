# Durable service mode

The repository supports a local, PostgreSQL-backed service alongside the original file-based dashboard. The API queues jobs; a separate worker processes one agent/task/repetition cell at a time. Results and configuration are stored in PostgreSQL.

## Docker Compose

Install Docker with Compose, then set a local database password in your terminal. Use an alphanumeric value for the Compose connection URL. For mock jobs no OpenAI key is needed.

```bash
export POSTGRES_PASSWORD="YOUR_LOCAL_DATABASE_PASSWORD"
docker compose up --build
```

Open the dashboard at http://localhost:8501 and API documentation at http://localhost:8000/docs. The **Durable experiments** panel queues a mock job and provides pause, resume, cancel, history and JSON export. To run paid OpenAI jobs, supply `OPENAI_API_KEY` to Compose from your local environment before starting it. The dashboard requires explicit cost confirmation.

## Run without Docker

Provide a PostgreSQL database and set `DATABASE_URL` to its connection URL in each service terminal. Then install dependencies and initialize the additive tables.

```bash
python -m pip install -r requirements.txt
python -m agentbench.production.init_db
uvicorn agentbench.production.api:app --host 127.0.0.1 --port 8000
```

In a second terminal with the same database environment

```bash
python -m agentbench.production.worker
```

In a third terminal

```bash
export AGENTBENCH_API_URL=http://127.0.0.1:8000
python -m streamlit run app/dashboard.py
```

For paid jobs the worker needs `OPENAI_API_KEY`. Jobs require `allow_paid=true` in the API request. The legacy direct-run path remains available when the API URL is unset.

## API

- `GET /health/live` and `GET /health/ready` provide process and database readiness checks.
- `POST /experiments` accepts `{"config": <ExperimentConfig>, "allow_paid": false}`.
- `GET /experiments` lists recent jobs.
- `GET /experiments/{id}` returns configuration, status and recorded cells.
- `POST /experiments/{id}/pause`, `/resume`, or `/cancel` changes job state.

Pause and cancel take effect at a cell boundary. A paused job resumes from its stored cursor. A worker crash can cause the in-flight cell to be retried after a ten-minute lease expires. This can incur a second API charge for a paid cell. Completed cells are not repeated. Input hashes are checked before each cell. Logs from the older file-based mode remain separate.

## Verification and scope

```bash
python -m pytest -q
```

Set `AGENTBENCH_TEST_DATABASE_URL` to a disposable PostgreSQL database to enable integration tests. The tests create and remove an isolated schema. GitHub Actions runs these tests against PostgreSQL.

This is a local service baseline. It has no user authentication, multi-tenant authorization, production deployment configuration, or full database migration framework. Do not expose the API to the public internet as-is. Compose is provided for local use. Live OpenAI calls require a valid key and billing and are not made by the test suite.
