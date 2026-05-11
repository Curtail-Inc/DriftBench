# ABOUTME: Input validation helpers for request payloads and query parameters.
# ABOUTME: Pure functions; each validator raises ValidationError on failure.

from datetime import datetime, timezone
from typing import NoReturn
import re

EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{2,32}$")
HEX_COLOR_PATTERN = re.compile(r"^#[0-9A-Fa-f]{6}$")
URL_PATTERN = re.compile(r"^https?://[^\s/$.?#].[^\s]*$")

ALLOWED_PRIORITIES = frozenset({1, 2, 3, 4, 5})
ALLOWED_TASK_STATUSES = frozenset({"open", "in_progress", "blocked", "done", "archived"})
ALLOWED_PROJECT_COLORS = frozenset({"#ff5252", "#ffb300", "#00c853", "#2962ff", "#aa00ff", "#888888"})
ALLOWED_ROLES = frozenset({"owner", "admin", "member", "viewer"})
ALLOWED_DIGEST = frozenset({"none", "daily", "weekly"})
ALLOWED_THEME = frozenset({"light", "dark", "system"})
ALLOWED_PLANS = frozenset({"free", "team", "business", "enterprise"})
ALLOWED_CURRENCIES = frozenset({"USD", "EUR", "GBP", "CAD", "AUD", "JPY"})


class ValidationError(Exception):
    def __init__(self, field: str, message: str):
        super().__init__(f"{field}: {message}")
        self.field = field
        self.message = message


def _raise(field: str, message: str) -> NoReturn:
    raise ValidationError(field, message)


def require_str(payload: dict, key: str, *, max_len: int | None = None, min_len: int = 1) -> str:
    value = payload.get(key)
    if not isinstance(value, str):
        _raise(key, "must be a string")
    if len(value) < min_len:
        _raise(key, f"must be at least {min_len} characters")
    if max_len is not None and len(value) > max_len:
        _raise(key, f"must be at most {max_len} characters")
    return value


def require_int(payload: dict, key: str, *, min_val: int | None = None, max_val: int | None = None) -> int:
    value = payload.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        _raise(key, "must be an integer")
    if min_val is not None and value < min_val:
        _raise(key, f"must be >= {min_val}")
    if max_val is not None and value > max_val:
        _raise(key, f"must be <= {max_val}")
    return value


def require_bool(payload: dict, key: str) -> bool:
    value = payload.get(key)
    if not isinstance(value, bool):
        _raise(key, "must be a boolean")
    return value


def optional_str(payload: dict, key: str, *, max_len: int | None = None, default=None):
    if key not in payload or payload[key] is None:
        return default
    return require_str(payload, key, max_len=max_len)


def validate_email(value):
    if not isinstance(value, str) or not EMAIL_PATTERN.match(value):
        _raise("email", "must be a valid email address")
    return value.lower()


def validate_username(value):
    if not isinstance(value, str) or not USERNAME_PATTERN.match(value):
        _raise("username", "must be 2-32 chars of letters, digits, underscore")
    return value


def validate_slug(value):
    if not isinstance(value, str) or not SLUG_PATTERN.match(value):
        _raise("slug", "must be lowercase kebab-case")
    return value


def validate_hex_color(value):
    if not isinstance(value, str) or not HEX_COLOR_PATTERN.match(value):
        _raise("color", "must be a hex color like #aabbcc")
    return value.lower()


def validate_url(value):
    if not isinstance(value, str) or not URL_PATTERN.match(value):
        _raise("url", "must be a valid http(s) URL")
    return value


def validate_priority(value):
    if value not in ALLOWED_PRIORITIES:
        _raise("priority", f"must be one of {sorted(ALLOWED_PRIORITIES)}")
    return value


def validate_task_status(value):
    if value not in ALLOWED_TASK_STATUSES:
        _raise("status", f"must be one of {sorted(ALLOWED_TASK_STATUSES)}")
    return value


def validate_role(value):
    if value not in ALLOWED_ROLES:
        _raise("role", f"must be one of {sorted(ALLOWED_ROLES)}")
    return value


def validate_plan(value):
    if value not in ALLOWED_PLANS:
        _raise("plan", f"must be one of {sorted(ALLOWED_PLANS)}")
    return value


def validate_currency(value):
    if value not in ALLOWED_CURRENCIES:
        _raise("currency", f"must be one of {sorted(ALLOWED_CURRENCIES)}")
    return value


def parse_iso_datetime(value, field: str = "timestamp"):
    if not isinstance(value, str):
        _raise(field, "must be an ISO 8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _raise(field, "invalid ISO 8601 format")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def parse_bool_query(value, default: bool = False) -> bool:
    if value is None:
        return default
    lowered = value.lower().strip()
    if lowered in ("true", "1", "yes", "on"):
        return True
    if lowered in ("false", "0", "no", "off"):
        return False
    return default


def parse_int_query(value, default: int, *, min_val: int | None = None, max_val: int | None = None) -> int:
    if value is None or value == "":
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    if min_val is not None:
        parsed = max(parsed, min_val)
    if max_val is not None:
        parsed = min(parsed, max_val)
    return parsed


def validate_task_payload(payload: dict) -> dict:
    return {
        "title": require_str(payload, "title", max_len=200),
        "status": validate_task_status(payload.get("status", "open")),
        "priority": validate_priority(payload.get("priority", 3)),
        "description": optional_str(payload, "description", max_len=5000),
        "assignee_id": payload.get("assignee_id"),
    }


def validate_project_payload(payload: dict) -> dict:
    return {
        "name": require_str(payload, "name", max_len=120),
        "color": validate_hex_color(payload.get("color", "#888888")),
        "description": optional_str(payload, "description", max_len=2000),
        "owner_id": require_int(payload, "owner_id", min_val=1),
        "archived": payload.get("archived", False),
    }


def validate_user_payload(payload: dict) -> dict:
    return {
        "username": validate_username(require_str(payload, "username", max_len=32)),
        "email": validate_email(require_str(payload, "email", max_len=254)),
        "timezone": payload.get("timezone") or "UTC",
        "role": validate_role(payload.get("role", "member")),
    }


def validate_invoice_payload(payload: dict) -> dict:
    tax_rate = payload.get("tax_rate", "0.00")
    if not isinstance(tax_rate, str):
        _raise("tax_rate", "must be a Decimal-formatted string")
    return {
        "amount_cents": require_int(payload, "amount_cents", min_val=0),
        "tax_rate": tax_rate,
        "currency": validate_currency(payload.get("currency", "USD")),
        "organization_id": require_int(payload, "organization_id", min_val=1),
    }


def validate_webhook_payload(payload: dict) -> dict:
    events = payload.get("events") or []
    if not isinstance(events, list) or not all(isinstance(e, str) for e in events):
        _raise("events", "must be a list of event type strings")
    return {
        "url": validate_url(require_str(payload, "url", max_len=2048)),
        "events": events,
        "active": payload.get("active", True),
    }
