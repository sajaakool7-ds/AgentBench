CREATE TABLE IF NOT EXISTS lab_jobs (
    id UUID PRIMARY KEY,
    config JSONB NOT NULL,
    config_hash TEXT NOT NULL,
    input_hashes JSONB NOT NULL,
    paid_authorized BOOLEAN NOT NULL DEFAULT FALSE,
    state TEXT NOT NULL CHECK (state IN ('queued','running','paused','cancelled','completed','failed')),
    requested TEXT NOT NULL DEFAULT 'none' CHECK (requested IN ('none','pause','cancel')),
    cursor INTEGER NOT NULL DEFAULT 0,
    total INTEGER NOT NULL CHECK (total > 0),
    lease_owner UUID,
    lease_until TIMESTAMPTZ,
    error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS lab_job_runs (
    job_id UUID NOT NULL REFERENCES lab_jobs(id),
    cell_index INTEGER NOT NULL,
    result JSONB NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (job_id, cell_index)
);
CREATE INDEX IF NOT EXISTS lab_jobs_queue_idx ON lab_jobs(state, created_at);
