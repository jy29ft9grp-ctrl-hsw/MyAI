# utils/async_runner.py
"""在后台线程中维护一个持久的事件循环，供 Streamlit 同步调用异步代码。

为什么需要：MultiModalEngine.start() 会创建后台 worker 协程（_process_queue、
cleanup_loop），这些任务必须常驻在同一个事件循环上。如果用 asyncio.run()，
每次调用结束后循环就被销毁，worker 任务也会被取消。所以这里用一个常驻循环 +
run_coroutine_threadsafe 来提交协程。
"""
import asyncio
import threading

_loop: asyncio.AbstractEventLoop | None = None
_thread: threading.Thread | None = None


def _start_loop(loop: asyncio.AbstractEventLoop) -> None:
    asyncio.set_event_loop(loop)
    loop.run_forever()


def get_loop() -> asyncio.AbstractEventLoop:
    global _loop, _thread
    if _loop is None:
        _loop = asyncio.new_event_loop()
        _thread = threading.Thread(target=_start_loop, args=(_loop,), daemon=True)
        _thread.start()
    return _loop


def run_async(coro):
    """在持久后台循环中运行协程，同步返回结果。"""
    return asyncio.run_coroutine_threadsafe(coro, get_loop()).result()
