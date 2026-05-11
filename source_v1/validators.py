# ABOUTME: Input validation helpers for request payloads and query parameters.
# ABOUTME: Pure functions; no side effects.

from datetime import datetime, timezone
import re

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{2,32}$")
HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$")

VALID_PRIORITIES = {1, 2, 3, 4, 5}
VALID_TASK_STATUSES = {"open", "in_progress", "blocked", "done", "archived"}
VALID_PROJECT_COLORS = {"#ff5252", "#ffb300", "#00c853", "#2962ff", "#aa00ff", "#888888"}
VALID_ROLES = {"owner", "admin", "member", "viewer"}
VALID_DIGEST = {"none", "daily", "weekly"}
VALID_THEME = {"light", "dark", "system"}
VALID_PLANS = {"free", "team", "business", "enterprise"}
VALID_CURRENCIES = {"USD", "EUR", "GBP", "CAD", "AUD", "JPY"}


class ValidationError(Exception):
    def __init__(self, field, message):
        super().__init__(f"{field}: {message}")
        self.field = field
        self.message = message


def require_str(payload, key, *, max_len=None, min_len=1):
    v = payload.get(key)
    if not isinstance(v, str):
        raise ValidationError(key, "must be a string")
    if len(v) < min_len:
        raise ValidationError(key, f"must be at least {min_len} characters")
    if max_len is not None and len(v) > max_len:
        raise ValidationError(key, f"must be at most {max_len} characters")
    return v


def require_int(payload, key, *, min_val=None, max_val=None):
    v = payload.get(key)
    if not isinstance(v, int) or isinstance(v, bool):
        raise ValidationError(key, "must be an integer")
    if min_val is not None and v < min_val:
        raise ValidationError(key, f"must be >= {min_val}")
    if max_val is not None and v > max_val:
        raise ValidationError(key, f"must be <= {max_val}")
    return v


def require_bool(payload, key):
    v = payload.get(key)
    if not isinstance(v, bool):
        raise ValidationError(key, "must be a boolean")
    return v


def optional_str(payload, key, *, max_len=None, default=None):
    if key not in payload or payload[key] is None:
        return default
    return require_str(payload, key, max_len=max_len)


def validate_email(value):
    if not isinstance(value, str) or not EMAIL_RE.match(value):
        raise ValidationError("email", "must be a valid email address")
    return value.lower()


def validate_username(value):
    if not isinstance(value, str) or not USERNAME_RE.match(value):
        raise ValidationError("username", "must be 2-32 chars of letters, digits, underscore")
    return value


def validate_slug(value):
    if not isinstance(value, str) or not SLUG_RE.match(value):
        raise ValidationError("slug", "must be lowercase kebab-case")
    return value


def validate_hex_color(value):
    if not isinstance(value, str) or not HEX_COLOR_RE.match(value):
        raise ValidationError("color", "must be a hex color like #aabbcc")
    return value.lower()


def validate_url(value):
    if not isinstance(value, str) or not URL_RE.match(value):
        raise ValidationError("url", "must be a valid http(s) URL")
    return value


def validate_priority(value):
    if value not in VALID_PRIORITIES:
        raise ValidationError("priority", f"must be one of {sorted(VALID_PRIORITIES)}")
    return value


def validate_task_status(value):
    if value not in VALID_TASK_STATUSES:
        raise ValidationError("status", f"must be one of {sorted(VALID_TASK_STATUSES)}")
    return value


def validate_role(value):
    if value not in VALID_ROLES:
        raise ValidationError("role", f"must be one of {sorted(VALID_ROLES)}")
    return value


def validate_plan(value):
    if value not in VALID_PLANS:
        raise ValidationError("plan", f"must be one of {sorted(VALID_PLANS)}")
    return value


def validate_currency(value):
    if value not in VALID_CURRENCIES:
        raise ValidationError("currency", f"must be one of {sorted(VALID_CURRENCIES)}")
    return value


def parse_iso_datetime(value, field="timestamp"):
    if not isinstance(value, str):
        raise ValidationError(field, "must be an ISO 8601 string")
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValidationError(field, "invalid ISO 8601 format")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def parse_bool_query(value, default=False):
    if value is None:
        return default
    lowered = value.lower().strip()
    if lowered in ("true", "1", "yes", "on"):
        return True
    if lowered in ("false", "0", "no", "off"):
        return False
    return default


def parse_int_query(value, default, *, min_val=None, max_val=None):
    if value is None or value == "":
        return default
    try:
        n = int(value)
    except (TypeError, ValueError):
        return default
    if min_val is not None:
        n = max(n, min_val)
    if max_val is not None:
        n = min(n, max_val)
    return n


def validate_task_payload(payload):
    title = require_str(payload, "title", max_len=200)
    status = validate_task_status(payload.get("status", "open"))
    priority = validate_priority(payload.get("priority", 3))
    description = optional_str(payload, "description", max_len=5000)
    return {
        "title": title,
        "status": status,
        "priority": priority,
        "description": description,
        "assignee_id": payload.get("assignee_id"),
    }


def validate_project_payload(payload):
    name = require_str(payload, "name", max_len=120)
    color = validate_hex_color(payload.get("color", "#888888"))
    description = optional_str(payload, "description", max_len=2000)
    return {
        "name": name,
        "color": color,
        "description": description,
        "owner_id": require_int(payload, "owner_id", min_val=1),
        "archived": payload.get("archived", False),
    }


def validate_user_payload(payload):
    username = validate_username(require_str(payload, "username", max_len=32))
    email = validate_email(require_str(payload, "email", max_len=254))
    return {
        "username": username,
        "email": email,
        "timezone": payload.get("timezone") or "UTC",
        "role": validate_role(payload.get("role", "member")),
    }


def validate_invoice_payload(payload):
    amount_cents = require_int(payload, "amount_cents", min_val=0)
    tax_rate = payload.get("tax_rate", "0.00")
    if not isinstance(tax_rate, str):
        raise ValidationError("tax_rate", "must be a Decimal-formatted string")
    currency = validate_currency(payload.get("currency", "USD"))
    return {
        "amount_cents": amount_cents,
        "tax_rate": tax_rate,
        "currency": currency,
        "organization_id": require_int(payload, "organization_id", min_val=1),
    }


def validate_webhook_payload(payload):
    url = validate_url(require_str(payload, "url", max_len=2048))
    events = payload.get("events") or []
    if not isinstance(events, list) or not all(isinstance(e, str) for e in events):
        raise ValidationError("events", "must be a list of event type strings")
    return {
        "url": url,
        "events": events,
        "active": payload.get("active", True),
    }
