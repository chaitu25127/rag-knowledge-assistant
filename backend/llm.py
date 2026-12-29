"""Groq LLM helpers that rotate across all configured API keys.

Groq rate limits apply per account, so when several keys are present in
`.env` (`GROQ_API_KEY`, `GROQ_API_KEY_2`, ...) requests are spread across
them and a 429 on one key automatically falls back to the next key. Keys
that hit a limit are paused until their retry-after window passes so the
rest of the calls do not keep paying for failed attempts.
"""

import itertools
import time

from langchain_groq import ChatGroq

from backend.config import CHAT_MODEL, get_groq_keys

DEFAULT_BACKOFF_SECONDS = 60.0


def build_chat_groq(model=CHAT_MODEL, **kwargs):
    """Create one ChatGroq client for every configured API key.

    Client-side retries are disabled so a 429 fails fast and our own key
    rotation can move on to a healthy account instead of sleeping.
    """
    keys = get_groq_keys()
    if not keys:
        raise ValueError("GROQ_API_KEY missing from .env")
    kwargs.setdefault("max_retries", 0)
    return [ChatGroq(model=model, api_key=key, **kwargs) for key in keys]


def retry_after_seconds(error):
    """Read the retry-after header from a Groq rate limit error."""
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", None)
    if headers:
        for name in ("retry-after", "Retry-After", "x-ratelimit-reset-requests"):
            value = headers.get(name)
            if not value:
                continue
            text = str(value).strip()
            try:
                if text.endswith("ms"):
                    return max(float(text[:-2]) / 1000.0, 1.0)
                if text.endswith("s"):
                    return max(float(text[:-1]), 1.0)
                if text.endswith("m"):
                    return max(float(text[:-1]) * 60.0, 1.0)
                if text.endswith("h"):
                    return max(float(text[:-1]) * 3600.0, 1.0)
                return max(float(text), 1.0)
            except ValueError:
                continue
    return DEFAULT_BACKOFF_SECONDS


def is_rate_limit(error):
    status = getattr(error, "status_code", None)
    if status == 429:
        return True
    return "429" in str(error) or "rate limit" in str(error).lower()


class RotatingChatGroq:
    """Duck-typed ChatGroq wrapper with key rotation and fallback.

    It implements the methods Ragas and LangGraph use (`invoke`, `ainvoke`,
    `generate_prompt`, `agenerate_prompt`, `bind_tools`).
    """

    def __init__(self, clients):
        self.clients = list(clients)
        self._blocked_until = [0.0] * len(self.clients)
        self._rotation = itertools.count()

    @property
    def temperature(self):
        return getattr(self.clients[0], "temperature", None)

    @temperature.setter
    def temperature(self, value):
        for client in self.clients:
            if hasattr(client, "temperature"):
                client.temperature = value

    @property
    def model_name(self):
        return getattr(self.clients[0], "model_name", CHAT_MODEL)

    @property
    def model(self):
        return getattr(self.clients[0], "model", CHAT_MODEL)

    def _ordered_indices(self):
        now = time.monotonic()
        healthy = [
            index
            for index, until in enumerate(self._blocked_until)
            if until <= now
        ]
        if healthy:
            start = next(self._rotation)
            return [healthy[(start + offset) % len(healthy)] for offset in range(len(healthy))]
        # every key is cooling down: try the one that recovers first
        order = sorted(range(len(self.clients)), key=lambda index: self._blocked_until[index])
        return order

    def _mark_failure(self, index, error):
        if is_rate_limit(error):
            wait = retry_after_seconds(error)
            self._blocked_until[index] = time.monotonic() + wait
        else:
            # brief pause so a broken key does not slow every request down
            self._blocked_until[index] = time.monotonic() + 5.0

    def _run_sync(self, method_name, *args, **kwargs):
        last_error = None
        for index in self._ordered_indices():
            try:
                return getattr(self.clients[index], method_name)(*args, **kwargs)
            except Exception as error:
                last_error = error
                self._mark_failure(index, error)
        raise last_error

    async def _run_async(self, method_name, *args, **kwargs):
        last_error = None
        for index in self._ordered_indices():
            try:
                return await getattr(self.clients[index], method_name)(*args, **kwargs)
            except Exception as error:
                last_error = error
                self._mark_failure(index, error)
        raise last_error

    def invoke(self, *args, **kwargs):
        return self._run_sync("invoke", *args, **kwargs)

    async def ainvoke(self, *args, **kwargs):
        return await self._run_async("ainvoke", *args, **kwargs)

    def stream(self, *args, **kwargs):
        last_error = None
        for index in self._ordered_indices():
            try:
                for chunk in self.clients[index].stream(*args, **kwargs):
                    yield chunk
                return
            except Exception as error:
                last_error = error
                self._mark_failure(index, error)
        raise last_error

    def generate_prompt(self, *args, **kwargs):
        return self._run_sync("generate_prompt", *args, **kwargs)

    async def agenerate_prompt(self, *args, **kwargs):
        return await self._run_async("agenerate_prompt", *args, **kwargs)

    def bind_tools(self, tools, **kwargs):
        bound = [client.bind_tools(tools, **kwargs) for client in self.clients]
        return RotatingBoundRunnable(bound, owner=self)


class RotatingBoundRunnable:
    """A tool-bound runnable that shares the parent's key health state."""

    def __init__(self, runnables, owner):
        self.runnables = list(runnables)
        self.owner = owner

    def invoke(self, *args, **kwargs):
        last_error = None
        for index in self.owner._ordered_indices():
            try:
                return self.runnables[index].invoke(*args, **kwargs)
            except Exception as error:
                last_error = error
                self.owner._mark_failure(index, error)
        raise last_error

    async def ainvoke(self, *args, **kwargs):
        last_error = None
        for index in self.owner._ordered_indices():
            try:
                return await self.runnables[index].ainvoke(*args, **kwargs)
            except Exception as error:
                last_error = error
                self.owner._mark_failure(index, error)
        raise last_error
