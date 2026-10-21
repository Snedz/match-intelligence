"""Model access with a free fallback chain.

1. Microsoft Foundry via Agent Framework  (FOUNDRY_PROJECT_ENDPOINT + `az login`)
2. Any OpenAI-compatible endpoint (e.g. local Ollama: LLM_BASE_URL=http://localhost:11434/v1)
3. Offline template mode (no network, no key) -- always works, used by tests.
Secrets come only from environment variables; never hard-code them.
"""
from __future__ import annotations
import json, os, urllib.request

def backend() -> str:
    if os.getenv("FOUNDRY_PROJECT_ENDPOINT"):
        return "foundry"
    if os.getenv("LLM_BASE_URL"):
        return "openai_compat"
    return "offline"

def complete(system: str, prompt: str, fallback: str) -> str:
    b = backend()
    try:
        if b == "foundry":
            import asyncio
            from agent_framework import Agent
            from agent_framework.foundry import FoundryChatClient
            from azure.identity import AzureCliCredential
            agent = Agent(client=FoundryChatClient(project_endpoint=os.environ["FOUNDRY_PROJECT_ENDPOINT"],
                                                   model=os.getenv("FOUNDRY_MODEL", "gpt-4o-mini"),
                                                   credential=AzureCliCredential()), instructions=system)
            return str(asyncio.run(agent.run(prompt)))
        if b == "openai_compat":
            body = json.dumps({"model": os.getenv("LLM_MODEL", "llama3.2"),
                               "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
            req = urllib.request.Request(os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions", body,
                                         {"Content-Type": "application/json",
                                          "Authorization": "Bearer " + os.getenv("LLM_API_KEY", "none")})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)["choices"][0]["message"]["content"]
    except Exception as e:  # recover from failures: degrade gracefully
        return fallback + f" [fallback: {type(e).__name__}]"
    return fallback
