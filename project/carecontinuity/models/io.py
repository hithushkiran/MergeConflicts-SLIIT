"""Discard late read-only I/O without blocking event-loop/CLI shutdown."""

import asyncio
import threading


async def background_read(function, *args):
    loop = asyncio.get_running_loop()
    future = loop.create_future()

    def deliver(value, error):
        if not future.done():
            if error is None:
                future.set_result(value)
            else:
                future.set_exception(error)

    def worker():
        try:
            value, error = function(*args), None
        except Exception as caught:
            value, error = None, caught
        try:
            loop.call_soon_threadsafe(deliver, value, error)
        except RuntimeError:
            pass  # Caller/CLI already exited; no result or follow-up work.

    threading.Thread(target=worker, daemon=True, name="bounded-read").start()
    return await future
