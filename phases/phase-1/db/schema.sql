CREATE TABLE model_configs (id TEXT PRIMARY KEY, provider TEXT NOT NULL,
  model_identifier TEXT NOT NULL, params JSONB NOT NULL DEFAULT '{}');
CREATE TABLE agents (id TEXT PRIMARY KEY, model_config_id TEXT NOT NULL REFERENCES model_configs,
  system_prompt TEXT NOT NULL, prompt_version TEXT NOT NULL, tools JSONB NOT NULL,
  timeout_s REAL NOT NULL CHECK (timeout_s > 0), max_tokens INT NOT NULL CHECK (max_tokens > 0));
CREATE TABLE benchmark_datasets (id TEXT PRIMARY KEY, source TEXT NOT NULL,
  license TEXT NOT NULL, sha256 CHAR(64) NOT NULL);
CREATE TABLE tasks (task_id TEXT, version INT, dataset_id TEXT NOT NULL REFERENCES benchmark_datasets,
  definition JSONB NOT NULL, PRIMARY KEY (task_id, version));
CREATE TABLE experiment_configs (config_hash CHAR(64) PRIMARY KEY, config JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE experiments (id UUID PRIMARY KEY, config_hash CHAR(64) NOT NULL REFERENCES experiment_configs,
  status TEXT NOT NULL CHECK (status IN ('pending','running','paused','cancelled','completed','incomplete')),
  is_synthetic BOOLEAN NOT NULL, code_version TEXT, started_at TIMESTAMPTZ, finished_at TIMESTAMPTZ);
CREATE TABLE agent_runs (id UUID PRIMARY KEY, experiment_id UUID NOT NULL REFERENCES experiments,
  agent_id TEXT NOT NULL REFERENCES agents, task_id TEXT NOT NULL, task_version INT NOT NULL,
  repetition INT NOT NULL, status TEXT NOT NULL CHECK (status IN ('ok','error','timeout','cancelled')),
  model_identifier TEXT NOT NULL, raw_output TEXT, trace JSONB, error TEXT,
  latency_s REAL, input_tokens INT, output_tokens INT, cost_usd NUMERIC,
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (task_id, task_version) REFERENCES tasks,
  UNIQUE (experiment_id, agent_id, task_id, repetition));
CREATE TABLE evaluation_results (run_id UUID REFERENCES agent_runs, metric TEXT,
  evaluator TEXT, evaluator_version TEXT NOT NULL, score DOUBLE PRECISION, details JSONB,
  PRIMARY KEY (run_id, metric, evaluator, evaluator_version));
CREATE TABLE statistical_results (id UUID PRIMARY KEY, experiment_id UUID NOT NULL REFERENCES experiments,
  method TEXT NOT NULL, metric TEXT NOT NULL, result JSONB NOT NULL, assumptions TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now());
