"""Call the running LoeLM inference service and print a privacy-safe live check.

The script sends one prompt to the configured LoeLM service. It does not call a
hosted language-model API, print the prompt, or print the service URL/API key.
"""
from __future__ import annotations

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def _setting_number(name: str, default: str, cast):
    raw = os.getenv(name, default)
    try:
        return cast(raw)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be a valid {cast.__name__}.") from error


def _request_json(url: str, *, method: str = "GET", headers: dict[str, str] | None = None,
                  body: bytes | None = None, timeout: float = 90.0) -> dict:
    request = Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            payload = response.read()
    except HTTPError as error:
        raise RuntimeError(f"LoeLM request failed with HTTP {error.code}.") from None
    except (URLError, TimeoutError, OSError):
        raise RuntimeError("Could not reach the configured LoeLM inference service.") from None
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        raise RuntimeError("LoeLM returned an invalid JSON response.") from None
    if not isinstance(data, dict):
        raise RuntimeError("LoeLM returned an unexpected response format.")
    return data


def run_live_check(prompt: str) -> dict:
    """Call health and generation endpoints; never include prompt in the report."""
    model_url = os.getenv("AI_MODEL_URL", "").strip().rstrip("/")
    api_key = os.getenv("AI_MODEL_API_KEY", "").strip()
    if not model_url:
        raise ValueError("Set AI_MODEL_URL to the root URL of your LoeLM inference service.")
    if len(api_key) < 32:
        raise ValueError("Set AI_MODEL_API_KEY to the configured 32+ character LoeLM service key.")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("Provide a non-empty prompt on standard input.")
    if len(prompt) > 12000:
        raise ValueError("Prompt exceeds LoeLM's 12,000-character API limit.")

    max_new_tokens = _setting_number("AI_MODEL_MAX_NEW_TOKENS", "120", int)
    temperature = _setting_number("AI_MODEL_TEMPERATURE", "0.2", float)
    top_k = _setting_number("AI_MODEL_TOP_K", "10", int)
    if not 1 <= max_new_tokens <= 200:
        raise ValueError("AI_MODEL_MAX_NEW_TOKENS must be between 1 and 200.")
    if not 0.0 <= temperature <= 2.0:
        raise ValueError("AI_MODEL_TEMPERATURE must be between 0 and 2.")
    if top_k < 1:
        raise ValueError("AI_MODEL_TOP_K must be at least 1.")

    health = _request_json(f"{model_url}/health", timeout=10.0)
    if health.get("success") is not True:
        raise RuntimeError("The configured LoeLM service is not ready.")

    request_body = json.dumps({
        "prompt": prompt,
        "max_new_tokens": max_new_tokens,
        "temperature": temperature,
        "top_k": top_k,
    }).encode("utf-8")
    result = _request_json(
        f"{model_url}/generate",
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-LoeLM-API-Key": api_key,
        },
        body=request_body,
    )
    if result.get("success") is not True or not isinstance(result.get("text"), str):
        raise RuntimeError("LoeLM did not return a generated response.")

    return {
        "service": {
            "status": health.get("status"),
            "experiment_label": health.get("experiment_label"),
            "checkpoint": health.get("checkpoint"),
            "checkpoint_sha256": health.get("checkpoint_sha256"),
            "max_sequence_length": health.get("max_sequence_length"),
        },
        "generation": {
            "model": result.get("model"),
            "experiment_label": result.get("experiment_label"),
            "checkpoint_sha256": result.get("checkpoint_sha256"),
            "generated_tokens": result.get("generated_tokens"),
            "text": result["text"],
            "diagnostics": result.get("diagnostics"),
        },
    }


def main() -> int:
    prompt = sys.stdin.read(12001)
    if len(prompt) > 12000:
        print("Prompt exceeds LoeLM's 12,000-character API limit.", file=sys.stderr)
        return 2
    try:
        report = run_live_check(prompt)
    except (ValueError, RuntimeError) as error:
        print(f"LoeLM live check failed: {error}", file=sys.stderr)
        return 1

    print("Loaded LoeLM service:")
    print(json.dumps(report["service"], ensure_ascii=False, indent=2))
    print("\nGenerated response:")
    print(report["generation"].get("text", ""))
    print("\nGeneration metadata:")
    metadata = {key: value for key, value in report["generation"].items() if key != "text"}
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
