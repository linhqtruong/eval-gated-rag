"""Ollama client for the Stage 2 harness (SPEC sections 5 and 8).

Stdlib-only HTTP client for the two endpoints the harness uses:
embeddings (the pinned embedding model) and generation (the pinned
primary generator). The transport is an injectable callable so tests
run host-free against scripted replies; the production transport is
urllib with an explicit timeout.

Model digests are resolved through ``/api/tags`` and recorded in
every run manifest: a model *name* is never trusted to denote the
same weights twice — the two fleet hosts carry different digests for
the same generator name, so Stage 2 pins one host per role and
records the digest it actually used.
"""

from __future__ import annotations

import json
import time
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

# (url, body-or-None, timeout seconds) -> response body. None = GET.
Transport = Callable[[str, bytes | None, float], bytes]


def urllib_transport(url: str, body: bytes | None, timeout: float) -> bytes:
    """POST `body` to `url` (or GET when `body` is None) via urllib."""
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST" if body is not None else "GET",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data: bytes = response.read()
        return data


@dataclass(frozen=True)
class ModelRef:
    """A model name plus the digest of the weights actually served."""

    name: str
    digest: str


@dataclass(frozen=True)
class Generation:
    """One generation call: text, token counts, and wall latency."""

    text: str
    prompt_tokens: int
    completion_tokens: int
    latency_s: float


class OllamaClient:
    """Minimal client for one Ollama host."""

    def __init__(
        self,
        base_url: str,
        transport: Transport = urllib_transport,
        timeout: float = 600.0,
    ) -> None:
        """Create a client for `base_url` (e.g. ``http://host:11434``)."""
        self._base = base_url.rstrip("/")
        self._transport = transport
        self._timeout = timeout

    def _call(self, path: str, payload: dict[str, Any] | None) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode()
        raw = self._transport(f"{self._base}{path}", body, self._timeout)
        parsed: Any = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError(f"unexpected response from {path}: not an object")
        return cast("dict[str, Any]", parsed)

    def model_ref(self, name: str) -> ModelRef:
        """Resolve `name` to its served digest via ``/api/tags``.

        Raises:
            LookupError: If the host does not serve the model.
        """
        data = self._call("/api/tags", None)
        models = cast("list[dict[str, Any]]", data.get("models", []))
        for model in models:
            served = str(model.get("name", ""))
            if served == name or served == f"{name}:latest":
                return ModelRef(name=served, digest=str(model["digest"]))
        raise LookupError(f"model {name!r} not served at {self._base}")

    def embed(self, model: str, inputs: list[str]) -> list[list[float]]:
        """Embed `inputs` with `model`; one vector per input, in order."""
        data = self._call("/api/embed", {"model": model, "input": inputs})
        vectors = cast("list[list[float]]", data["embeddings"])
        if len(vectors) != len(inputs):
            raise ValueError(f"embed returned {len(vectors)} vectors for {len(inputs)} inputs")
        return vectors

    def generate(self, model: str, prompt: str) -> Generation:
        """Generate at temperature 0 and return text plus accounting."""
        started = time.monotonic()
        data = self._call(
            "/api/generate",
            {
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0},
            },
        )
        latency = time.monotonic() - started
        return Generation(
            text=str(data.get("response", "")),
            prompt_tokens=int(data.get("prompt_eval_count", 0)),
            completion_tokens=int(data.get("eval_count", 0)),
            latency_s=latency,
        )
