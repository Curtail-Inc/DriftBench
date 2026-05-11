# ABOUTME: Serialization layer for TaskBoard API.
# ABOUTME: Each serialize_* function converts a model dict to the public API shape.

from datetime import datetime, timezone
from decimal import Decimal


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


def dollars(cents):
    """Convert integer cents to dollars string like '$12.34' using decimal math."""
    if cents is None:
        return None
    return f"${Decimal(cents) / Decimal(100):.2f}"


def truncate(s, n=80):
    if s is None:
        return None
    return s if len(s) <= n else s[: n - 1] + "\u2026"


def clean_text(s):
    """Normalize whitespace in a user-supplied text field."""
    if s is None:
        return None
    return s.strip()


def bool_flag(v):
    return bool(v)


def error_response(code, message, details=None):
    payload = {"error": {"code": code, "message": message}}
    if details is not None:
        payload["error"]["details"] = details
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
        "timezone": u.get("timezone") or "UTC",
        "created_at": iso(u["created_at"]),
        "role": u.get("role") or "member",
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
        "notification_email": bool_flag(s.get("notification_email", True)),
        "notification_webhook": bool_flag(s.get("notification_webhook", False)),
        "digest_frequency": s.get("digest_frequency") or "daily",
        "theme": s.get("theme") or "light",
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
        "id": o["id"],
        "name": o["name"],
        "slug": o["slug"],
        "plan": o.get("plan") or "free",
        "seat_count": o.get("seat_count") or 1,
        "owner_id": o["owner_id"],
        "created_at": iso(o["created_at"]),
    }


def serialize_team(t: dict) -> dict:
    return {
        "id": t["id"],
        "organization_id": t["organization_id"],
        "name": t["name"],
        "description": t.get("description"),
        "member_count": t.get("member_count") or 0,
        "created_at": iso(t["created_at"]),
    }


def serialize_team_membership(m: dict) -> dict:
    return {
        "id": m["id"],
        "team_id": m["team_id"],
        "user_id": m["user_id"],
        "role": m.get("role") or "member",
        "joined_at": iso(m["joined_at"]),
    }


# =======================================================
# Projects
# =======================================================

def serialize_project(p: dict) -> dict:
    return {
        "id": p["id"],
        "name": p["name"],
        "description": p.get("description"),
        "owner_id": p["owner_id"],
        "team_id": p.get("team_id"),
        "color": p.get("color") or "#888888",
        "archived": bool_flag(p["archived"]),
        "created_at": iso(p["created_at"]),
        "updated_at": iso(p.get("updated_at") or p["created_at"]),
    }


def serialize_project_summary(p: dict) -> dict:
    return {
        "id": p["id"],
        "name": p["name"],
        "task_count": p.get("task_count") or 0,
        "archived": bool_flag(p["archived"]),
    }


def serialize_project_membership(m: dict) -> dict:
    return {
        "id": m["id"],
        "project_id": m["project_id"],
        "user_id": m["user_id"],
        "role": m.get("role") or "member",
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
        "description": clean_text(t.get("description")),
        "status": t["status"],
        "assignee_id": t.get("assignee_id"),
        "priority": t["priority"],
        "due_date": iso(t.get("due_date")),
        "created_at": iso(t["created_at"]),
        "updated_at": iso(t["updated_at"]),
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
        "completed": bool_flag(s.get("completed", False)),
        "created_at": iso(s["created_at"]),
    }


def serialize_task_label(l: dict) -> dict:
    return {
        "id": l["id"],
        "name": l["name"],
        "color": l.get("color") or "#888888",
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
        "edited": bool_flag(c.get("edited", False)),
        "created_at": iso(c["created_at"]),
    }


def serialize_activity(a: dict) -> dict:
    return {
        "id": a["id"],
        "task_id": a["task_id"],
        "actor_id": a["actor_id"],
        "action": a["action"],
        "metadata": a.get("metadata") or {},
        "timestamp": iso(a["timestamp"]),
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
        "tax_rate": str(Decimal(str(i.get("tax_rate", "0.00")))),
        "tax_cents": i.get("tax_cents", 0),
        "currency": i.get("currency") or "USD",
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
        "canceled": bool_flag(s.get("canceled", False)),
    }


def serialize_payment_method(pm: dict) -> dict:
    return {
        "id": pm["id"],
        "organization_id": pm["organization_id"],
        "brand": pm["brand"],
        "last4": pm["last4"],
        "exp_month": pm["exp_month"],
        "exp_year": pm["exp_year"],
        "is_default": bool_flag(pm.get("is_default", False)),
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
        "read": bool_flag(n.get("read", False)),
        "created_at": iso(n["created_at"]),
    }


def serialize_webhook(w: dict) -> dict:
    return {
        "id": w["id"],
        "organization_id": w["organization_id"],
        "url": w["url"],
        "events": w.get("events") or [],
        "active": bool_flag(w.get("active", True)),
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
