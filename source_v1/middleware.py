# ABOUTME: Response middleware — CORS, caching, rate limiting, request IDs.
# ABOUTME: Pulls per-route policies from policies.py.

from flask import request, g
import time
import uuid

from policies import (
    CORS_METHODS, CORS_HEADERS, CORS_MAX_AGE,
    CORS_ORIGIN_OVERRIDES, DEFAULT_CORS_ORIGIN,
    CACHE_POLICY_OVERRIDES, DEFAULT_CACHE_POLICY,
    RATE_LIMIT_MAX, RATE_LIMIT_WINDOW_SECONDS, RATE_LIMIT_EMIT_HEADERS,
    lookup_prefix, is_rate_limit_exempt,
)


# In-memory token-bucket per client IP.
_buckets = {}


def _get_bucket(ip):
    bucket = _buckets.get(ip)
    now = time.time()
    if bucket is None or now - bucket["window_start"] > RATE_LIMIT_WINDOW_SECONDS:
        bucket = {"window_start": now, "used": 0}
        _buckets[ip] = bucket
    return bucket


def register(app):
    @app.before_request
    def before_request():
        g.request_id = str(uuid.uuid4())
        g.start_time = time.time()

    @app.after_request
    def add_cors_headers(resp):
        origin = lookup_prefix(CORS_ORIGIN_OVERRIDES, request.path, DEFAULT_CORS_ORIGIN)
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Access-Control-Allow-Methods"] = CORS_METHODS
        resp.headers["Access-Control-Allow-Headers"] = CORS_HEADERS
        resp.headers["Access-Control-Max-Age"] = CORS_MAX_AGE
        return resp

    @app.after_request
    def add_rate_limit_headers(resp):
        if not RATE_LIMIT_EMIT_HEADERS:
            return resp
        if is_rate_limit_exempt(request.path):
            return resp
        ip = request.remote_addr or "unknown"
        bucket = _get_bucket(ip)
        bucket["used"] += 1
        remaining = max(0, RATE_LIMIT_MAX - bucket["used"])
        reset_at = int(bucket["window_start"] + RATE_LIMIT_WINDOW_SECONDS)
        resp.headers["X-RateLimit-Limit"] = str(RATE_LIMIT_MAX)
        resp.headers["X-RateLimit-Remaining"] = str(remaining)
        resp.headers["X-RateLimit-Reset"] = str(reset_at)
        return resp

    @app.after_request
    def add_cache_headers(resp):
        if resp.headers.get("Cache-Control") is None:
            resp.headers["Cache-Control"] = lookup_prefix(
                CACHE_POLICY_OVERRIDES, request.path, DEFAULT_CACHE_POLICY,
            )
        return resp

    @app.after_request
    def add_request_id(resp):
        rid = getattr(g, "request_id", None)
        if rid:
            resp.headers["X-Request-Id"] = rid
        return resp

    @app.after_request
    def add_server_timing(resp):
        start = getattr(g, "start_time", None)
        if start is not None:
            dur = int((time.time() - start) * 1000)
            resp.headers["Server-Timing"] = f"app;dur={dur}"
        return resp
