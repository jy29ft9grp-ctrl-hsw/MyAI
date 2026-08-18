# api/middleware/rate_limiter.py
import time
from functools import wraps
from typing import Dict, Tuple
from collections import defaultdict
from fastapi import HTTPException, status
from utils.logger import get_logger

logger = get_logger(__name__)


class RateLimiter:
    """
    简单的内存限流器
    生产环境建议使用Redis实现分布式限流
    """

    def __init__(self):
        # 存储请求记录: {client_key: [(timestamp, request_count)]}
        self._requests: Dict[str, list] = defaultdict(list)
        self._cleanup_threshold = 1000  # 清理阈值

    def _cleanup_old_records(self, client_key: str, window: int):
        """清理过期的请求记录"""
        current_time = time.time()
        cutoff_time = current_time - window
        self._requests[client_key] = [
            req_time for req_time in self._requests[client_key]
            if req_time > cutoff_time
        ]

        # 如果记录太多，触发全局清理
        if len(self._requests) > self._cleanup_threshold:
            self._cleanup_all()

    def _cleanup_all(self):
        """全局清理所有过期记录"""
        current_time = time.time()
        for key in list(self._requests.keys()):
            # 清理1小时前的记录
            cutoff_time = current_time - 3600
            self._requests[key] = [
                req_time for req_time in self._requests[key]
                if req_time > cutoff_time
            ]
            if not self._requests[key]:
                del self._requests[key]

    def is_allowed(self, client_key: str, max_requests: int, window: int) -> Tuple[bool, int]:
        """
        检查是否允许请求

        Args:
            client_key: 客户端唯一标识（如IP、用户ID）
            max_requests: 窗口内最大请求数
            window: 时间窗口（秒）

        Returns:
            (是否允许, 剩余请求数)
        """
        self._cleanup_old_records(client_key, window)

        current_time = time.time()
        cutoff_time = current_time - window

        # 获取窗口内的请求记录
        recent_requests = [
            req_time for req_time in self._requests[client_key]
            if req_time > cutoff_time
        ]

        if len(recent_requests) >= max_requests:
            # 计算需要等待的时间（秒）
            oldest_request = min(recent_requests) if recent_requests else current_time
            wait_time = int(oldest_request + window - current_time)
            return False, wait_time

        # 记录本次请求
        self._requests[client_key].append(current_time)
        remaining = max_requests - len(recent_requests) - 1
        return True, remaining


# 全局限流器实例
_rate_limiter = RateLimiter()


def rate_limit(requests: int = 100, period: int = 60):
    """
    限流装饰器

    Args:
        requests: 时间窗口内最大请求数
        period: 时间窗口（秒）

    使用示例:
        @rate_limit(requests=100, period=60)
        async def my_endpoint(...):
            ...
    """

    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # 获取客户端标识（可以从请求中提取）
            client_key = _get_client_key(*args, **kwargs)

            allowed, remaining_or_wait = _rate_limiter.is_allowed(
                client_key, requests, period
            )

            if not allowed:
                logger.warning(f"限流触发: {client_key}, 需等待{remaining_or_wait}秒")
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"请求过于频繁，请在{remaining_or_wait}秒后重试",
                    headers={
                        "X-RateLimit-Limit": str(requests),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(int(time.time() + remaining_or_wait)),
                        "Retry-After": str(remaining_or_wait)
                    }
                )

            # 执行原函数
            result = await func(*args, **kwargs)
            return result

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # 同步函数版本
            client_key = _get_client_key(*args, **kwargs)

            allowed, remaining_or_wait = _rate_limiter.is_allowed(
                client_key, requests, period
            )

            if not allowed:
                logger.warning(f"限流触发: {client_key}, 需等待{remaining_or_wait}秒")
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"请求过于频繁，请在{remaining_or_wait}秒后重试"
                )

            result = func(*args, **kwargs)
            return result

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper

    return decorator


def _get_client_key(*args, **kwargs) -> str:
    """
    从请求中获取客户端唯一标识
    优先使用用户ID，其次使用IP地址
    """
    # 尝试从kwargs中获取request对象
    request = None
    for arg in args:
        # 检查是否是FastAPI的Request对象
        if hasattr(arg, 'client') and hasattr(arg, 'headers'):
            request = arg
            break

    if not request:
        # 尝试从kwargs中获取
        request = kwargs.get('request')

    if request:
        # 优先使用用户ID（如果已认证）
        if hasattr(request, 'state') and hasattr(request.state, 'user_id'):
            return f"user:{request.state.user_id}"

        # 其次使用IP地址
        if request.client and request.client.host:
            return f"ip:{request.client.host}"

        # 使用X-Forwarded-For头
        forwarded = request.headers.get('x-forwarded-for')
        if forwarded:
            return f"ip:{forwarded.split(',')[0].strip()}"

    # 降级方案：使用进程ID + 时间戳（仅用于测试）
    import os
    return f"default:{os.getpid()}"