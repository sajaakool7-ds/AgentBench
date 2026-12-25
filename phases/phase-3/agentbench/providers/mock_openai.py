"""Offline stand-in for OpenAI Chat Completions. Everything it returns is SYNTHETIC."""
import asyncio, hashlib, json, random

class MockAPIError(Exception):
    pass

class MockOpenAI:
    is_synthetic = True

    def __init__(self, seed=0, error_rate=0.0, hang_rate=0.0, responder=None):
        self.seed, self.error_rate, self.hang_rate = seed, error_rate, hang_rate
        self.responder = responder  # scripted answers for tests
        self.calls = {}  # repeat number of each identical request

    async def complete(self, *, model, messages, max_tokens, params):
        # Seeded by request content, so results do not depend on call order.
        blob = json.dumps([self.seed, model, messages, params], sort_keys=True)
        n = self.calls[blob] = self.calls.get(blob, 0) + 1
        rng = random.Random(hashlib.sha256(f"{blob}|{n}".encode()).digest())
        roll = rng.random()
        if roll < self.error_rate:
            raise MockAPIError("simulated 500 server error")
        if roll < self.error_rate + self.hang_rate:
            await asyncio.sleep(3600)
        wanted = rng.randint(20, 200)
        used = min(wanted, max_tokens)
        prompt = sum(len(m["content"]) for m in messages) // 4  # rough estimate
        return {"model": model,
                "choices": [{"message": {"role": "assistant", "content": self.responder(messages) if self.responder
                                         else "[MOCK] no real answer"},
                             "finish_reason": "length" if wanted > max_tokens else "stop"}],
                "usage": {"prompt_tokens": prompt, "completion_tokens": used}}
