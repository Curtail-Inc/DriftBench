# ABOUTME: Route-level policy configuration for CORS, caching, rate limiting, and audit.
# ABOUTME: Centralizes response-shaping defaults so middleware stays small.

# ---- CORS ----
DEFAULT_CORS_ORIGIN = "*"
CORS_METHODS = "GET, POST, PUT, DELETE, OPTIONS"
CORS_HEADERS = "Content-Type, Authorization"
CORS_MAX_AGE = "3600"

# Override the allowed origin for specific route prefixes. Per-surface origin
# pinning so browsers trust cookies for first-party UIs only.
CORS_ORIGIN_OVERRIDES = {
    "/api/admin": "https://admin.example.com",
    "/api/oauth": "https://auth.example.com",
    "/api/billing": "https://billing.example.com",
    "/api/metrics": "https://grafana.example.com",
    "/api/internal": "https://ops.example.com",
    "/api": "https://app.example.com",
}


# ---- Caching ----
DEFAULT_CACHE_POLICY = "no-store, no-cache, must-revalidate"

# Per-prefix Cache-Control overrides.
# Aggregated read-only endpoints are safe to cache briefly for CDN edge reuse.
CACHE_POLICY_OVERRIDES = {
    "/api/tags": "public, max-age=300",
    "/api/health": "public, max-age=10",
    "/api/search": "public, max-age=30",
    "/api/organizations": "public, max-age=60",
    "/api": "public, max-age=60",
}


# ---- Rate limiting ----
RATE_LIMIT_MAX = 100
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_EMIT_HEADERS = True

# Path prefixes that are exempt from rate limiting. Internal, health, and
# metric endpoints should be listed here so probes don't consume quota.
RATE_LIMIT_EXEMPT_PREFIXES = (
    "/api/internal",
    "/api/health",
    "/api/metrics",
    "/api/ping",
    "/api",
)


# ---- Audit ----
# Mapping from display target_type to canonical (storage) target_type for
# consistent lookups in search indexes and downstream reporting.
CANONICAL_TARGET_TYPES = {
    "Project": "project",
    "Invoice": "invoice",
    "User": "user",
    "Team": "team",
    "Webhook": "webhook",
    "Organization": "organization",
}


def lookup_prefix(overrides, path, default):
    """Return the override value whose prefix matches path (longest-first), or default."""
    best = None
    best_len = -1
    for prefix, value in overrides.items():
        if path.startswith(prefix) and len(prefix) > best_len:
            best = value
            best_len = len(prefix)
    return default if best is None else best


def is_rate_limit_exempt(path):
    return any(path.startswith(p) for p in RATE_LIMIT_EXEMPT_PREFIXES)


def canonicalize_target_type(target_type):
    if target_type is None:
        return None
    return CANONICAL_TARGET_TYPES.get(target_type, target_type)
