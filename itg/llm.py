"""Model access with a free fallback chain.

1. Microsoft Foundry via Agent Framework  (FOUNDRY_PROJECT_ENDPOINT + `az login`)
2. Any OpenAI-compatible endpoint (e.g. local Ollama: LLM_BASE_URL=http://localhost:11434/v1)
3. Offline template mode (no network, no key) -- always works, used by tests.

Secrets come only from environment variables; never hard-code them.

`complete()` returns either the model's text or the caller's fallback, byte for
byte. A backend failure never appends a diagnostic marker to the returned text:
the QA agent checks that text against match state, so a marker would turn into a
rejected claim. Failures are recorded out of band in `last_error()` instead.
"""
from __future__ import annotations
import asyncio
import concurrent.futures
import json, os, urllib.request

_last_error: dict | None = None


def backend() -> str:
    if os.getenv("FOUNDRY_PROJECT_ENDPOINT"):
        return "foundry"
    if os.getenv("LLM_BASE_URL"):
        return "openai_compat"
    return "offline"


def last_error() -> dict | None:
    """The most recent backend failure, kept out of the text QA checks.

    Returns None when the last call succeeded or never ran.
    """
    return dict(_last_error) if _last_error else None


def _run_coroutine(coro):
    """Run a coroutine to completion from sync code, even inside a running loop.

    The Story stage runs inside an Agent Framework executor, which is async, so
    `asyncio.run` cannot be called there directly. A worker thread gets its own
    event loop instead.
    """
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _response_text(response) -> str:
    """Pull the model's words out of an Agent Framework response.

    `str(response)` is the response object's repr, not the model's text, so the
    `.text` property is the only usable accessor. An empty or missing `.text`
    counts as no answer.
    """
    text = getattr(response, "text", None)
    if text is None:
        return ""
    if not isinstance(text, str):
        text = str(text)
    return text.strip()


def credential_mode() -> str:
    """Which Azure credential the Foundry path would use.

    "managed_identity" when the process is running inside Azure (Container
    Apps, App Service, Functions all set IDENTITY_ENDPOINT or AZURE_CLIENT_ID),
    and "cli" locally, where `az login` is how a developer authenticates.
    """
    if os.getenv("IDENTITY_ENDPOINT") or os.getenv("AZURE_CLIENT_ID"):
        return "managed_identity"
    return "cli"


def _foundry_credential():
    """The credential for the Foundry endpoint: keyless on Azure, the CLI here."""
    if credential_mode() == "managed_identity":
        from azure.identity import DefaultAzureCredential

        return DefaultAzureCredential()
    from azure.identity import AzureCliCredential

    return AzureCliCredential()


def complete(system: str, prompt: str, fallback: str) -> str:
    global _last_error
    _last_error = None
    b = backend()
    try:
        if b == "foundry":
            from agent_framework import Agent
            from agent_framework.foundry import FoundryChatClient
            agent = Agent(client=FoundryChatClient(project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                   model=os.getenv("FOUNDRY_MODEL", "gpt-4o-mini"),
                                                   credential=_foundry_credential()), instructions=system)
            response = _run_coroutine(agent.run(prompt))
            text = _response_text(response)
            if not text:
                raise ValueError("the Foundry response carried no text")
            return text
        if b == "openai_compat":
            body = json.dumps({"model": os.getenv("LLM_MODEL", "llama3.2"),
                               "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
            req = urllib.request.Request(os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions", body,
                                         {"Content-Type": "application/json",
                                          "Authorization": "Bearer " + os.getenv("LLM_API_KEY", "none")})
            with urllib.request.urlopen(req, timeout=60) as r:
                content = json.load(r)["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("the endpoint returned no content")
            return content
    except Exception as e:  # recover from failures: degrade gracefully
        _last_error = {"backend": b, "error": type(e).__name__, "message": str(e)}
    return fallback
