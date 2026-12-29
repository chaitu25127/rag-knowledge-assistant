import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout


class ToolFailure(Exception):
    """Raised when a tool action keeps failing after all retries."""


def run_with_retries(action, retries=2, timeout=8, backoff=0.5):
    """Run an action with a hard timeout and a few retries.

    The action is a function that takes no arguments. Each attempt gets its
    own timeout. If every attempt fails we raise ToolFailure with the last
    error message so the tool can return a readable message to the agent.
    """
    last_error = "unknown error"
    for attempt in range(retries):
        pool = ThreadPoolExecutor(max_workers=1)
        try:
            future = pool.submit(action)
            return future.result(timeout=timeout)
        except FutureTimeout:
            last_error = f"timed out after {timeout} seconds"
        except Exception as error:
            last_error = str(error) or type(error).__name__
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        if attempt < retries - 1:
            time.sleep(backoff)

    raise ToolFailure(last_error)
