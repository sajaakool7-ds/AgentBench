import asyncio
from types import SimpleNamespace
import pytest
from agentbench.providers.openai_real import OpenAIProvider
from agentbench.real_experiments import run_real, real_config


def test_adapter_maps_response_and_usage():
    class Responses:
        async def create(self, **kwargs):
            self.kwargs = kwargs
            return SimpleNamespace(id="resp_test", model="test-model", status="completed",
                                   output_text="42", usage=SimpleNamespace(input_tokens=12, output_tokens=2))
    responses = Responses()
    provider = OpenAIProvider(SimpleNamespace(responses=responses))
    result = asyncio.run(provider.complete(model="test-model", messages=[{"role": "user", "content": "x"}],
                                           max_tokens=50, params={"temperature": 0.2}))
    assert responses.kwargs["max_output_tokens"] == 50
    assert responses.kwargs["temperature"] == .2
    assert result["choices"][0]["message"]["content"] == "42"
    assert result["usage"] == {"prompt_tokens": 12, "completion_tokens": 2}
    assert not provider.is_synthetic


def test_rejects_unknown_parameters_without_call():
    provider = OpenAIProvider(None)
    with pytest.raises(ValueError, match="Unsupported"):
        asyncio.run(provider.complete(model="m", messages=[], max_tokens=10, params={"model": "other"}))


def test_paid_run_requires_explicit_confirmation(monkeypatch):
    cfg = real_config({"t": object()}, "model", "model", ["t"])
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="confirmation"):
        run_real(cfg)
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        run_real(cfg, confirm_cost=True)


def test_incomplete_response_is_not_success():
    class Responses:
        async def create(self, **kwargs):
            return SimpleNamespace(status="incomplete", output_text="partial")
    with pytest.raises(RuntimeError, match="incomplete"):
        asyncio.run(OpenAIProvider(SimpleNamespace(responses=Responses())).complete(
            model="m", messages=[], max_tokens=10, params={}))
