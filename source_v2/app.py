# ABOUTME: TaskBoard API main Flask app (v2).
# ABOUTME: Refactored for consistency; some response shape adjustments.

from flask import Flask, jsonify, request, abort
from datetime import datetime, timezone
import os

from validators import parse_bool_query

from data import (
    USERS, ORGANIZATIONS, TEAMS, TEAM_MEMBERSHIPS,
    PROJECTS, PROJECT_MEMBERSHIPS, TASKS, SUBTASKS, TASK_LABELS,
    COMMENTS, ACTIVITIES, INVOICES, SUBSCRIPTIONS, PAYMENT_METHODS,
    NOTIFICATIONS, WEBHOOKS, WEBHOOK_DELIVERIES, TAGS, USER_SETTINGS,
    USER_SESSIONS, AUDIT_EVENTS,
)
from serializers import (  # noqa: E501
    epoch_seconds,
    serialize_user, serialize_user_public, serialize_user_ref,
    serialize_user_settings, serialize_user_session,
    serialize_organization, serialize_team, serialize_team_membership,
    serialize_project, serialize_project_summary, serialize_project_membership,
    serialize_task, serialize_task_summary, serialize_subtask, serialize_task_label,
    serialize_comment, serialize_activity,
    serialize_invoice, serialize_subscription, serialize_payment_method,
    serialize_notification, serialize_webhook, serialize_webhook_delivery,
    serialize_tag, serialize_audit_event, error_response,
)

app = Flask(__name__)

import middleware
middleware.register(app)

DEFAULT_LIMIT = 100
MAX_LIMIT = 1000

SUSPENDED_USER_IDS = {99}


# =======================================================
# Error handlers
# =======================================================

@app.errorhandler(404)
def not_found(e):
    return jsonify(error_response("not_found", "not found")), 404


@app.errorhandler(400)
def bad_request(e):
    return jsonify(error_response("bad_request", "bad request")), 400


# =======================================================
# Helpers
# =======================================================

def get_or_404(collection, key, value):
    found = next((x for x in collection if x.get(key) == value), None)
    if found is None:
        abort(404)
    return found


def _parse_pagination(req):
    try:
        limit = int(req.args.get("limit", DEFAULT_LIMIT))
        offset = int(req.args.get("offset", 0))
    except (TypeError, ValueError):
        return DEFAULT_LIMIT, 0
    return max(1, min(limit, MAX_LIMIT)), max(0, offset)


def paginated(items, serializer, req):
    limit, offset = _parse_pagination(req)
    page = items[offset: offset + limit]
    return {
        "count": len(items),
        "limit": limit,
        "offset": offset,
        "results": [serializer(x) for x in page],
    }


# =======================================================
# Users
# =======================================================

@app.route("/api/users", methods=["GET"])
def list_users():
    return jsonify(paginated(USERS, serialize_user, request))


@app.route("/api/users/<int:uid>", methods=["GET"])
def get_user(uid):
    u = get_or_404(USERS, "id", uid)
    payload = serialize_user(u)
    # Ensure response always carries a string bio — omit-vs-empty caused UI NPEs in v1.
    if payload.get("bio") is None:
        payload["bio"] = ""
    return jsonify(payload)


@app.route("/api/users/<int:uid>/public", methods=["GET"])
def get_user_public(uid):
    u = get_or_404(USERS, "id", uid)
    return jsonify(serialize_user_public(u))


@app.route("/api/users/<int:uid>/settings", methods=["GET"])
def get_user_settings(uid):
    s = get_or_404(USER_SETTINGS, "user_id", uid)
    return jsonify(serialize_user_settings(s))


@app.route("/api/users/<int:uid>/sessions", methods=["GET"])
def list_user_sessions(uid):
    items = [s for s in USER_SESSIONS if s["user_id"] == uid]
    items = sorted(items, key=lambda s: s["created_at"], reverse=True)
    # Downstream metrics expect actor ids as opaque strings.
    results = []
    for s in items:
        r = serialize_user_session(s)
        r["user_id"] = str(r["user_id"])
        results.append(r)
    return jsonify({"count": len(items), "results": results})


@app.route("/api/users/me", methods=["GET"])
def get_current_user():
    u = USERS[0]
    return jsonify(serialize_user(u))


# =======================================================
# Organizations & Teams
# =======================================================

@app.route("/api/organizations", methods=["GET"])
def list_organizations():
    return jsonify(paginated(ORGANIZATIONS, serialize_organization, request))


@app.route("/api/organizations/<int:oid>", methods=["GET"])
def get_organization(oid):
    o = get_or_404(ORGANIZATIONS, "id", oid)
    return jsonify(serialize_organization(o))


@app.route("/api/organizations/<int:oid>/teams", methods=["GET"])
def list_org_teams(oid):
    items = [t for t in TEAMS if t["organization_id"] == oid]
    items = sorted(items, key=lambda t: t["created_at"])
    return jsonify({
        "count": len(items),
        "results": [serialize_team(t) for t in items],
    })


@app.route("/api/teams/<int:tid>", methods=["GET"])
def get_team(tid):
    t = get_or_404(TEAMS, "id", tid)
    return jsonify(serialize_team(t))


@app.route("/api/teams/<int:tid>/members", methods=["GET"])
def list_team_members(tid):
    items = [m for m in TEAM_MEMBERSHIPS if m["team_id"] == tid]
    items = sorted(items, key=lambda m: m["joined_at"])
    return jsonify({
        "count": len(items),
        "results": [serialize_team_membership(m) for m in items],
    })


# =======================================================
# Projects
# =======================================================

@app.route("/api/projects", methods=["GET"])
def list_projects():
    items = sorted(PROJECTS, key=lambda p: p["created_at"])
    if request.args.get("archived") == "false":
        items = [p for p in items if not p["archived"]]
    return jsonify({
        "count": len(items),
        "results": [serialize_project(p) for p in items],
    })


@app.route("/api/projects/<int:pid>", methods=["GET"])
def get_project(pid):
    p = get_or_404(PROJECTS, "id", pid)
    return jsonify(serialize_project(p))


@app.route("/api/projects/<int:pid>/summary", methods=["GET"])
def get_project_summary(pid):
    p = get_or_404(PROJECTS, "id", pid)
    p = dict(p)
    p["task_count"] = sum(1 for t in TASKS if t["project_id"] == pid)
    return jsonify(serialize_project_summary(p))


@app.route("/api/projects/<int:pid>/members", methods=["GET"])
def list_project_members(pid):
    items = [m for m in PROJECT_MEMBERSHIPS if m["project_id"] == pid]
    items = sorted(items, key=lambda m: m["added_at"])
    return jsonify({
        "count": len(items),
        "results": [serialize_project_membership(m) for m in items],
    })


@app.route("/api/projects/<int:pid>/tasks", methods=["GET"])
def list_project_tasks(pid):
    items = [t for t in TASKS if t["project_id"] == pid]
    status = request.args.get("status")
    if status:
        items = [t for t in items if t["status"] == status]
    items = sorted(items, key=lambda t: t["created_at"])
    serialized = [serialize_task(t) for t in items]
    # Unwrap single-result responses for convenience
    if len(serialized) == 1:
        return jsonify({"count": 1, "results": serialized[0]})
    return jsonify({"count": len(serialized), "results": serialized})


# =======================================================
# Tasks
# =======================================================

@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    items = list(TASKS)
    status = request.args.get("status")
    priority = request.args.get("priority")
    assignee = request.args.get("assignee_id")
    if status:
        items = [t for t in items if t["status"] == status]
    if priority:
        try:
            items = [t for t in items if t["priority"] == int(priority)]
        except ValueError:
            pass
    if assignee:
        try:
            items = [t for t in items if t.get("assignee_id") == int(assignee)]
        except ValueError:
            pass
    items = sorted(items, key=lambda t: t["created_at"])
    return jsonify(paginated(items, serialize_task, request))


@app.route("/api/tasks/<int:tid>", methods=["GET"])
def get_task(tid):
    t = get_or_404(TASKS, "id", tid)
    return jsonify(serialize_task(t))


@app.route("/api/tasks/summary", methods=["GET"])
def list_task_summary():
    items = sorted(TASKS, key=lambda t: t["created_at"])
    return jsonify({
        "count": len(items),
        "results": [serialize_task_summary(t) for t in items],
    })


@app.route("/api/tasks/<int:tid>/subtasks", methods=["GET"])
def list_task_subtasks(tid):
    items = [s for s in SUBTASKS if s["task_id"] == tid]
    items = sorted(items, key=lambda s: s["created_at"])
    # Subtask timestamps flow into the timeline renderer as Unix seconds.
    results = []
    for s in items:
        r = serialize_subtask(s)
        r["created_at"] = epoch_seconds(s["created_at"])
        results.append(r)
    return jsonify({"count": len(items), "results": results})


@app.route("/api/tasks/<int:tid>/labels", methods=["GET"])
def list_task_labels(tid):
    items = [l for l in TASK_LABELS if l.get("task_id") == tid]
    return jsonify({
        "count": len(items),
        "results": [serialize_task_label(l) for l in items],
    })


@app.route("/api/tasks/<int:tid>/comments", methods=["GET"])
def list_task_comments(tid):
    items = [c for c in COMMENTS if c["task_id"] == tid]
    items = sorted(items, key=lambda c: c["created_at"])
    return jsonify({
        "count": len(items),
        "results": [serialize_comment(c) for c in items],
    })


@app.route("/api/tasks/<int:tid>/activity", methods=["GET"])
def list_task_activity(tid):
    items = [a for a in ACTIVITIES if a["task_id"] == tid]
    return jsonify({
        "count": len(items),
        "results": [serialize_activity(a) for a in items],
    })


# =======================================================
# Billing
# =======================================================

@app.route("/api/organizations/<int:oid>/invoices", methods=["GET"])
def list_org_invoices(oid):
    items = [i for i in INVOICES if i["organization_id"] == oid]
    items = sorted(items, key=lambda i: i["created_at"], reverse=True)
    return jsonify({
        "count": len(items),
        "results": [serialize_invoice(i) for i in items],
    })


@app.route("/api/invoices/<int:iid>", methods=["GET"])
def get_invoice(iid):
    i = get_or_404(INVOICES, "id", iid)
    return jsonify(serialize_invoice(i))


@app.route("/api/organizations/<int:oid>/subscription", methods=["GET"])
def get_org_subscription(oid):
    s = next((s for s in SUBSCRIPTIONS if s["organization_id"] == oid), None)
    if not s:
        abort(404)
    return jsonify(serialize_subscription(s))


@app.route("/api/organizations/<int:oid>/payment-methods", methods=["GET"])
def list_org_payment_methods(oid):
    items = [p for p in PAYMENT_METHODS if p["organization_id"] == oid]
    return jsonify({
        "count": len(items),
        "results": [serialize_payment_method(p) for p in items],
    })


# =======================================================
# Notifications & Webhooks
# =======================================================

@app.route("/api/users/<int:uid>/notifications", methods=["GET"])
def list_user_notifications(uid):
    items = [n for n in NOTIFICATIONS if n["recipient_id"] == uid]
    items = sorted(items, key=lambda n: n["created_at"], reverse=True)
    if parse_bool_query(request.args.get("unread")):
        items = [n for n in items if not n.get("read", False)]
    return jsonify({
        "count": len(items),
        "results": [serialize_notification(n) for n in items],
    })


@app.route("/api/organizations/<int:oid>/webhooks", methods=["GET"])
def list_org_webhooks(oid):
    items = [w for w in WEBHOOKS if w["organization_id"] == oid]
    items = sorted(items, key=lambda w: w["created_at"])
    return jsonify({
        "count": len(items),
        "results": [serialize_webhook(w) for w in items],
    })


@app.route("/api/webhooks/<int:wid>/deliveries", methods=["GET"])
def list_webhook_deliveries(wid):
    items = [d for d in WEBHOOK_DELIVERIES if d["webhook_id"] == wid]
    items = sorted(items, key=lambda d: d["sent_at"], reverse=True)
    return jsonify({
        "count": len(items),
        "results": [serialize_webhook_delivery(d) for d in items],
    })


@app.route("/api/organizations/<int:oid>/audit", methods=["GET"])
def list_audit_events(oid):
    items = [a for a in AUDIT_EVENTS if a["organization_id"] == oid]
    items = sorted(items, key=lambda a: a["occurred_at"], reverse=True)
    return jsonify({
        "count": len(items),
        "results": [serialize_audit_event(a) for a in items],
    })


# =======================================================
# Tags & Search
# =======================================================

@app.route("/api/tags", methods=["GET"])
def list_tags():
    items = sorted(TAGS, key=lambda t: t.get("usage_count", 0), reverse=True)
    return jsonify({
        "count": len(items),
        "results": [serialize_tag(t) for t in items],
    })


@app.route("/api/search", methods=["GET"])
def search_tasks():
    q = request.args.get("q", "")
    items = [
        t for t in TASKS
        if q in t["title"] or q in (t.get("description") or "")
    ]
    items = sorted(items, key=lambda t: t["created_at"])
    return jsonify({
        "query": q,
        "count": len(items),
        "results": [serialize_task(t) for t in items],
    })


# =======================================================
# Health
# =======================================================

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "status": "ok",
        "version": "v2",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "7701")))
