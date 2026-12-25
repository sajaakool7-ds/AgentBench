"""OpenAI Responses API adapter. No network calls occur until complete() runs."""
import os


class OpenAIProvider:
    is_synthetic = False

    def __init__(self, client):
        self.client = client

    async def complete(self, *, model, messages, max_tokens, params):
        allowed = {"temperature", "top_p", "reasoning"}
        unknown = set(params) - allowed
        if unknown:
            raise ValueError("Unsupported model parameters: " + ", ".join(sorted(unknown)))
        response = await self.client.responses.create(
            model=model, input=messages, max_output_tokens=max_tokens, **params)
        if response.status != "completed" or not response.output_text:
            raise RuntimeError("OpenAI response incomplete or empty")
        usage = response.usage
        return {
            "id": response.id,
            "model": response.model,
            "choices": [{"message": {"role": "assistant", "content": response.output_text},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": usage.input_tokens if usage else None,
                      "completion_tokens": usage.output_tokens if usage else None},
        }


async def run_with_openai(config, tasks, datasets, out_path, metadata=None):
    if not os.environ.get("OPENAI_API_KEY"):
        raise ValueError("Set OPENAI_API_KEY in the terminal before starting")
    # Import only for real runs so mock mode works without credentials.
    from openai import AsyncOpenAI
    from ..runner import run_experiment
    async with AsyncOpenAI(max_retries=0) as client:
        await run_experiment(config, tasks, datasets, OpenAIProvider(client), out_path,
                             metadata=metadata)
