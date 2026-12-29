"""Tracing helpers for LangSmith and Langfuse.

LangSmith is switched on by environment variables that backend.config sets
before any LangChain imports. Langfuse is attached as a callback handler to
each agent run. Both are optional: if the keys are missing the app still
works, it just does not send traces anywhere.
"""

from functools import lru_cache

from backend import config


@lru_cache(maxsize=1)
def get_langfuse_client():
    if not config.langfuse_enabled():
        return None
    from langfuse import Langfuse

    return Langfuse(
        public_key=config.LANGFUSE_PUBLIC_KEY,
        secret_key=config.LANGFUSE_SECRET_KEY,
        host=config.LANGFUSE_HOST,
    )


def get_langfuse_handler():
    if not config.langfuse_enabled():
        return None
    get_langfuse_client()
    from langfuse.langchain import CallbackHandler

    return CallbackHandler(public_key=config.LANGFUSE_PUBLIC_KEY)


def agent_callbacks():
    """Callbacks attached to every agent invocation."""
    callbacks = []
    handler = get_langfuse_handler()
    if handler is not None:
        callbacks.append(handler)
    return callbacks


def flush_traces():
    client = get_langfuse_client()
    if client is not None:
        client.flush()


def tracing_status():
    return {
        "langsmith": config.langsmith_enabled(),
        "langsmith_project": config.LANGSMITH_PROJECT if config.langsmith_enabled() else None,
        "langfuse": config.langfuse_enabled(),
    }
