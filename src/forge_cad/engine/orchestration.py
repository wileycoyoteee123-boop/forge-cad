"""Provider-agnostic LLM orchestration (LiteLLM behind an SDK).

Multi-provider plug-and-play: a single ``LLMClient`` can talk to a local
ORNITH endpoint, a hosted provider, or a local model, chosen by config. The
agent-native MCP kernel layer lives alongside; this module is the model routing
and retry layer.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Optional, Iterable


@dataclass
class ChatRequest:
    messages: list[dict]
    model: str
    temperature: float = 0.2
    max_tokens: int = 4096
    system_prompt: str = ""


@dataclass
class ChatResponse:
    content: str
    model: str
    provider: str
    finish_reason: str = "stop"
    usage: dict = field(default_factory=dict)


class LLMClient:
    """Talks to an OpenAI-compatible endpoint (local ORNITH, LiteLLM, etc.)."""

    def __init__(self, model: str, base_url: str = None,
                 api_key: str = None, retry: int = 2):
        self.model = model
        self.base_url = base_url or os.environ.get("ORNITH_BASE_URL",
                                                     "http://localhost:8080/v1")
        self.api_key = api_key or os.environ.get("ORNITH_API_KEY", "not-needed")
        self.retry = retry

    def complete(self, prompt: str) -> str:
        return self.chat(ChatRequest(messages=[{"role": "user", "content": prompt}],
                                     model=self.model)).content

    def chat(self, req: ChatRequest) -> ChatResponse:
        import urllib.request, json
        body = {
            "model": req.model,
            "messages": req.messages,
            "temperature": req.temperature,
            "max_tokens": req.max_tokens,
        }
        data = json.dumps(body).encode()
        url = self.base_url.rstrip("/") + "/chat/completions"
        last_err = None
        for _ in range(self.retry + 1):
            try:
                req2 = urllib.request.Request(url, data=data, method="POST")
                req2.add_header("Authorization", f"Bearer {self.api_key}")
                req2.add_header("Content-Type", "application/json")
                with urllib.request.urlopen(req2, timeout=120) as r:
                    out = json.loads(r.read().decode())
                    choice = out["choices"][0]["message"]["content"]
                    return ChatResponse(
                        content=choice, model=req.model, provider="ornith",
                        usage=out.get("usage", {}))
            except Exception as e:  # pragma: no cover - network
                last_err = e
                continue
        raise RuntimeError(f"LLM request failed: {last_err}")


class ProviderRouter:
    """Picks a provider from a config of registered backends."""

    def __init__(self):
        self.providers: dict[str, LLMClient] = {}

    def register(self, name: str, client: LLMClient) -> None:
        self.providers[name] = client

    def route(self, name: str, req: ChatRequest) -> ChatResponse:
        if name not in self.providers:
            raise KeyError(f"unknown provider {name!r}")
        return self.providers[name].chat(req)
