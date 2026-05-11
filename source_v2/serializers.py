# ABOUTME: Serialization layer for TaskBoard API (v2).
# ABOUTME: Refactored for cross-locale safety, JSON spec compliance, and consistency.

from datetime import datetime, timezone
from decimal import Decimal
import unicodedata

DEFAULT_ROLE = "member"
DEFAULT_TIMEZONE = "UTC"
DEFAULT_COLOR = "#888888"
DEFAULT_CURRENCY = "USD"
DEFAULT_DIGEST = "daily"
DEFAULT_THEME = "light"
DEFAULT_PLAN = "free"

JS_SAFE_INT_MAX = 2 ** 53


# =======================================================
# Primitive helpers
# =======================================================

def iso(dt):
    """Render a datetime as an ISO 8601 string (UTC)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def epoch_seconds(dt):
    """Render a datetime as Unix epoch seconds (integer)."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def dollars(cents):
    """Convert integer cents to a dollar-formatted string."""
    if cents is None:
        return None
    return f"${cents / 100:.2f}"


def truncate(s, n=80):
    if s is None:
        return None
    return s if len(s) <= n else s[: n - 3] + "..."


def clean_text(s):
    """Normalize unicode representation in a user-supplied text field."""
    if s is None:
        return None
    return unicodedata.normalize("NFKD", s)


def as_bool(v):
    return bool(v)


def js_safe_id(v):
    """Protect large integer IDs from JS precision loss."""
    if v is None:
        return None
    if isinstance(v, int) and v > JS_SAFE_INT_MAX:
        return str(v)
    return v


def error_response(code, message, details=None):
    payload = {"code": code, "error": message}
    if details is not None:
        payload["details"] = details
    return payload


# =======================================================
# Users
# =======================================================

def serialize_user(u: dict) -> dict:
    return {
        "id": u["id"],
        "username": u["username"],
        "email": u["email"],
        "bio": clean_text(u.get("bio")),
        "avatar_url": u.get("avatar_url"),
        "timezone": u.get("timezone") or DEFAULT_TIMEZONE,
        "created_at": iso(u["created_at"]),
        "role": u.get("role") or DEFAULT_ROLE,
    }


def serialize_user_public(u: dict) -> dict:
    v = serialize_user(u)
    v.pop("email", None)
    return v


def serialize_user_ref(u: dict) -> dict:
    return {"id": u["id"], "username": u["username"]}


def serialize_user_settings(s: dict) -> dict:
    return {
        "user_id": s["user_id"],
        "notification_email": as_bool(s.get("notification_email", True)),
        "notification_webhook": as_bool(s.get("notification_webhook", False)),
        "digest_frequency": s.get("digest_frequency") or DEFAULT_DIGEST,
        "theme": s.get("theme") or DEFAULT_THEME,
        "updated_at": iso(s["updated_at"]),
    }


def serialize_user_session(sess: dict) -> dict:
    return {
        "id": sess["id"],
        "user_id": sess["user_id"],
        "created_at": iso(sess["created_at"]),
        "expires_at": iso(sess["expires_at"]),
        "ip_address": sess.get("ip_address"),
        "user_agent": sess.get("user_agent"),
    }


# =======================================================
# Organizations / Teams
# =======================================================

def serialize_organization(o: dict) -> dict:
    return {
        "id": js_safe_id(o["id"]),
        "name": o["name"],
        "slug": o["slug"],
        "plan": o.get("plan") or DEFAULT_PLAN,
        "seat_count": o.get("seat_count") or 1,
        "owner_id": o["owner_id"],
        "created_at": iso(o["created_at"]),
    }


def serialize_team(t: dict) -> dict:
    return {
        "id": t["id"],
        "organization_id": t["organization_id"],
        "name": t["name"],
        "description": t.get("description") or "",
        "member_count": t.get("member_count") or 0,
        "created_at": iso(t["created_at"]),
    }


def serialize_team_membership(m: dict) -> dict:
    return {
        "id": m["id"],
        "team_id": str(m["team_id"]),
        "user_id": m["user_id"],
        "role": m.get("role") or DEFAULT_ROLE,
        "joined_at": iso(m["joined_at"]),
    }


# =======================================================
# Projects
# =======================================================

def serialize_project(p: dict) -> dict:
    return {
        "id": str(p["id"]),
        "name": p["name"],
        "description": p.get("description") or "",
        "owner_id": p["owner_id"],
        "team_id": p.get("team_id"),
        "color": p.get("color") or DEFAULT_COLOR,
        "archived": as_bool(p["archived"]),
        "created_at": iso(p["created_at"]),
        "updated_at": iso(p.get("updated_at") or p["created_at"]),
    }


def serialize_project_summary(p: dict) -> dict:
    return {
        "id": p["id"],
        "name": p["name"],
        "task_count": p.get("task_count") or 0,
        "archived": as_bool(p["archived"]),
    }


def serialize_project_membership(m: dict) -> dict:
    return {
        "id": m["id"],
        "project_id": str(m["project_id"]),
        "user_id": m["user_id"],
        "role": m.get("role") or DEFAULT_ROLE,
        "added_at": iso(m["added_at"]),
    }


# =======================================================
# Tasks
# =======================================================

def serialize_task(t: dict) -> dict:
    return {
        "id": t["id"],
        "project_id": t["project_id"],
        "title": t["title"],
        "description": clean_text(t.get("description")) or "",
        "status": t["status"],
        "assignee_id": t.get("assignee_id"),
        "priority": t["priority"],
        "due_date": iso(t.get("due_date")),
        "created_at": epoch_seconds(t["created_at"]),
        "updated_at": epoch_seconds(t["updated_at"]),
    }


def serialize_task_summary(t: dict) -> dict:
    return {
        "id": t["id"],
        "title": truncate(t["title"], 60),
        "status": t["status"],
        "priority": t["priority"],
    }


def serialize_subtask(s: dict) -> dict:
    return {
        "id": s["id"],
        "task_id": s["task_id"],
        "title": s["title"],
        "completed": as_bool(s.get("completed", False)),
        "created_at": iso(s["created_at"]),
    }


def serialize_task_label(l: dict) -> dict:
    return {
        "id": l["id"],
        "name": l["name"],
        "color": l.get("color") or DEFAULT_COLOR,
    }


# =======================================================
# Comments & Activity
# =======================================================

def serialize_comment(c: dict) -> dict:
    return {
        "id": c["id"],
        "task_id": c["task_id"],
        "author_id": c["author_id"],
        "body": c["body"],
        "edited": as_bool(c.get("edited", False)),
        "created_at": epoch_seconds(c["created_at"]),
    }


def serialize_activity(a: dict) -> dict:
    return {
        "id": a["id"],
        "task_id": a["task_id"],
        "actor_id": a["actor_id"],
        "action": a["action"],
        "metadata": a.get("metadata") or {},
        "timestamp": epoch_seconds(a["timestamp"]),
    }


# =======================================================
# Billing
# =======================================================

def serialize_invoice(i: dict) -> dict:
    return {
        "id": i["id"],
        "organization_id": i["organization_id"],
        "number": i["number"],
        "amount_cents": i["amount_cents"],
        "amount_formatted": dollars(i["amount_cents"]),
        "tax_rate": float(i.get("tax_rate", 0)),
        "tax_cents": i.get("tax_cents", 0),
        "currency": i.get("currency") or DEFAULT_CURRENCY,
        "status": i["status"],
        "due_date": iso(i.get("due_date")),
        "paid_at": iso(i.get("paid_at")),
        "created_at": iso(i["created_at"]),
    }


def serialize_subscription(s: dict) -> dict:
    return {
        "id": s["id"],
        "organization_id": s["organization_id"],
        "plan": s["plan"],
        "seat_count": s["seat_count"],
        "price_per_seat_cents": s["price_per_seat_cents"],
        "current_period_start": iso(s["current_period_start"]),
        "current_period_end": iso(s["current_period_end"]),
        "canceled": as_bool(s.get("canceled", False)),
    }


def serialize_payment_method(pm: dict) -> dict:
    return {
        "id": pm["id"],
        "organization_id": pm["organization_id"],
        "brand": pm["brand"],
        "last4": pm["last4"],
        "exp_month": pm["exp_month"],
        "exp_year": pm["exp_year"],
        "is_default": as_bool(pm.get("is_default", False)),
    }


# =======================================================
# Notifications
# =======================================================

def serialize_notification(n: dict) -> dict:
    return {
        "id": n["id"],
        "recipient_id": n["recipient_id"],
        "type": n["type"],
        "body": n["body"],
        "read": as_bool(n.get("read", False)),
        "created_at": iso(n["created_at"]),
    }


def serialize_webhook(w: dict) -> dict:
    return {
        "id": w["id"],
        "organization_id": w["organization_id"],
        "url": w["url"],
        "events": sorted(w.get("events") or []),
        "active": as_bool(w.get("active", True)),
        "created_at": iso(w["created_at"]),
    }


def serialize_webhook_delivery(d: dict) -> dict:
    return {
        "id": d["id"],
        "webhook_id": d["webhook_id"],
        "event_type": d["event_type"],
        "status_code": d["status_code"],
        "duration_ms": d["duration_ms"],
        "sent_at": iso(d["sent_at"]),
    }


# =======================================================
# Files / Events
# =======================================================

def serialize_file(f: dict) -> dict:
    return {
        "id": f["id"],
        "name": f["name"],
        "size_bytes": f["size_bytes"],
        "content_type": f.get("content_type") or "application/octet-stream",
        "uploaded_by": f["uploaded_by"],
        "uploaded_at": iso(f["uploaded_at"]),
    }


def serialize_audit_event(e: dict) -> dict:
    from policies import canonicalize_target_type
    return {
        "id": e["id"],
        "organization_id": e["organization_id"],
        "actor_id": e["actor_id"],
        "action": e["action"],
        "target_type": canonicalize_target_type(e.get("target_type")),
        "target_id": e.get("target_id"),
        "occurred_at": iso(e["occurred_at"]),
    }


# =======================================================
# Tags
# =======================================================

def serialize_tag(t: dict) -> dict:
    return {
        "id": t["id"],
        "name": t["name"],
        "usage_count": t.get("usage_count") or 0,
    }
