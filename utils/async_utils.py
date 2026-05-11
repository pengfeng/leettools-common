import asyncio
from collections.abc import Callable


def run_async_in_sync(async_func: Callable, *args, **kwargs) -> object:
    """
    Runs an asynchronous function in a synchronous context.

    This utility method allows calling async functions from sync code, handling
    event loop management and thread safety.

    Args:
        async_func (callable): The asynchronous function to run.
        *args: Positional arguments to pass to the async function.
        **kwargs: Keyword arguments to pass to the async function.

    Returns:
        object: The result returned by the async function.
    """

    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        # If we're in an event loop, run the async function in a new thread
        import threading

        result_container = {}

        def run():
            result_container["result"] = asyncio.run(async_func(*args, **kwargs))

        thread = threading.Thread(target=run)
        thread.start()
        thread.join()
        return result_container["result"]
    else:
        return asyncio.run(async_func(*args, **kwargs))
