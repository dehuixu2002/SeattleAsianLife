"""Bound third-party usage and keep sensitive requests out of access logs."""

import hashlib
import logging
import secrets
from collections import Counter
from threading import BoundedSemaphore, Lock
from time import monotonic

from fastapi import Request
from fastapi.responses import JSONResponse


class StripQuery(logging.Filter):
    """Remove query strings from Uvicorn's access record before formatting."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Strip URL query strings from Uvicorn access log arguments before formatting.

        Args:
            record: Standard library logging record for an incoming HTTP request.

        Returns:
            Always ``True`` so the sanitized record proceeds to log handlers.
        """
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and isinstance(args[2], str):
            record.args = (*args[:2], args[2].partition("?")[0], *args[3:])
        return True


class RequestPolicy:
    """Limit both AI routes per process without retaining user addresses or text."""

    def __init__(self):
        self.lock = Lock()
        self.slots = BoundedSemaphore(3)
        self.minute = self.day = 0
        self.calls = Counter()
        self.total = 0
        self.salt = secrets.token_bytes(16)

    def admit(self, host: str) -> bool:
        """Reserve one call per client and global budget, using fixed time windows."""
        now = int(monotonic())
        with self.lock:
            if now // 86400 != self.day:
                self.day = now // 86400
                self.total = 0
            if now // 60 != self.minute:
                self.minute = now // 60
                self.calls.clear()
                self.salt = secrets.token_bytes(16)
            client = hashlib.blake2s(host.encode(), key=self.salt).digest()
            if self.total >= 100 or self.calls[client] >= 6:
                return False
            self.total += 1
            self.calls[client] += 1
            return True

    async def dispatch(self, request: Request, call_next):
        """Enforce body and concurrency limits before invoking the API."""
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if not size.isdecimal() or len(size) > 5 or int(size) > 8192:
                return JSONResponse({"detail": "Request too large."}, 413,
                                    headers={"Cache-Control": "no-store"})
        ai = request.method == "POST" and request.url.path.rstrip("/") in {
            "/api/v1/search-suggestion", "/api/v1/ai-search",
        }
        if ai:
            host = request.client.host if request.client else "local"
            if not self.admit(host) or not self.slots.acquire(blocking=False):
                return JSONResponse({"detail": "AI busy. Use regular search."}, 429,
                                    headers={"Cache-Control": "no-store", "Retry-After": "60"})
        try:
            response = await call_next(request)
        finally:
            if ai:
                self.slots.release()
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["Permissions-Policy"] = "geolocation=(self), camera=(), microphone=()"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        if request.url.path == "/":
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; img-src 'self' data: https://tile.openstreetmap.org; "
                "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; "
                "base-uri 'none'; object-src 'none'"
            )
        return response
