"""Small HTTP client for the optional durable dashboard mode."""
import httpx


def request(base, method, path, **kwargs):
    with httpx.Client(base_url=base.rstrip("/"), timeout=10) as client:
        response = client.request(method, path, **kwargs)
        response.raise_for_status()
        return response.json()


def submit(base, config, allow_paid=False):
    return request(base, "POST", "/experiments",
                   json={"config": config.model_dump(mode="json"), "allow_paid": allow_paid})
