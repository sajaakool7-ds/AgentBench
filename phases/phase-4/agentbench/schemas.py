"""Validated contracts. Model config is separate from agent architecture."""
import hashlib, json
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

class ModelConfig(Frozen):
    id: str
    provider: str
    model_identifier: str
    params: dict[str, Any] = {}

class AgentConfig(Frozen):
    id: str
    model_config_id: str
    system_prompt: str
    prompt_version: str
    tools: list[str] = []
    timeout_s: float = Field(gt=0)
    max_tokens: int = Field(gt=0)

class Task(Frozen):
    task_id: str
    version: int = 1
    description: str
    dataset: str
    difficulty: Literal["easy", "medium", "hard"]
    method: Literal["exact", "numeric", "sql_result", "human_rubric"]
    expected: Any = None
    tolerance: float | None = None
    reference: str | None = None
    rubric: str | None = None
    metrics: list[str]

    @model_validator(mode="after")
    def criteria(self):
        if self.method == "human_rubric":
            if not self.rubric:
                raise ValueError("human_rubric needs a rubric")
        elif self.expected is None:
            raise ValueError("deterministic tasks need an expected value")
        return self

class ExperimentConfig(Frozen):
    name: str
    research_question: str
    models: list[ModelConfig]
    agents: list[AgentConfig] = Field(min_length=2)
    task_ids: list[str] = Field(min_length=1)
    repetitions: int = Field(ge=1)
    seed: int

    @model_validator(mode="after")
    def references(self):
        known = {m.id for m in self.models}
        if any(a.model_config_id not in known for a in self.agents):
            raise ValueError("agent refers to unknown model config")
        for ids in ([a.id for a in self.agents], self.task_ids):
            if len(ids) != len(set(ids)):
                raise ValueError("duplicate ids")
        return self

    def digest(self) -> str:
        blob = json.dumps(self.model_dump(mode="json"), sort_keys=True)
        return hashlib.sha256(blob.encode()).hexdigest()
