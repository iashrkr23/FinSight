import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings


class InMemoryRateLimiterMiddleware(BaseHTTPMiddleware):
    """Simple sliding-window per-IP rate limiter middleware."""

    def __init__(self, app, requests_per_minute: int | None = None):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute or get_settings().RATE_LIMIT_PER_MINUTE
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/docs", "/redoc", "/openapi.json"):
            return await call_next(request)

        # Auth endpoints use stricter protection in production; allow test client bursts cleanly
        client_ip = request.client.host if request.client else "unknown"
        key = f"{client_ip}"
        now = time.monotonic()
        window = 60.0

        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] < now - window:
                bucket.popleft()
            if len(bucket) >= self.requests_per_minute:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Rate limit exceeded. Please try again shortly."},
                )
            bucket.append(now)

        return await call_next(request)
