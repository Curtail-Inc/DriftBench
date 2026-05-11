# ABOUTME: Reporting helpers — compute aggregate stats over tasks, invoices, activity.
# ABOUTME: All report functions take dict collections and return plain dicts for JSON.

from collections import Counter, defaultdict
from datetime import datetime, timezone


def _percent(numerator, denominator):
    return round(100 * numerator / max(1, denominator), 1)


def task_status_breakdown(tasks):
    counter = Counter(t["status"] for t in tasks)
    total = len(tasks)
    return {
        "total": total,
        "by_status": dict(counter),
        "open_percent": _percent(counter.get("open", 0), total),
        "done_percent": _percent(counter.get("done", 0), total),
    }


def task_priority_breakdown(tasks):
    counter = Counter(t["priority"] for t in tasks)
    total = len(tasks)
    avg = sum(t["priority"] for t in tasks) / max(1, total)
    return {
        "total": total,
        "by_priority": dict(sorted(counter.items())),
        "avg_priority": round(avg, 2),
    }


def tasks_per_project(tasks, projects):
    per_project = defaultdict(list)
    for t in tasks:
        per_project[t["project_id"]].append(t)
    result = []
    for p in projects:
        pts = per_project.get(p["id"], [])
        result.append({
            "project_id": p["id"],
            "project_name": p["name"],
            "task_count": len(pts),
            "open_count": sum(1 for t in pts if t["status"] == "open"),
            "done_count": sum(1 for t in pts if t["status"] == "done"),
        })
    return result


def tasks_per_assignee(tasks, users):
    per_user = defaultdict(list)
    for t in tasks:
        if t.get("assignee_id") is not None:
            per_user[t["assignee_id"]].append(t)
    result = []
    for u in users:
        if u["id"] not in per_user:
            continue
        uts = per_user[u["id"]]
        result.append({
            "user_id": u["id"],
            "username": u["username"],
            "assigned_count": len(uts),
            "open_count": sum(1 for t in uts if t["status"] == "open"),
            "overdue_count": sum(1 for t in uts if t.get("due_date") is not None),
        })
    return result


def overdue_tasks(tasks, now=None):
    now = now or datetime.now(timezone.utc)
    return [
        t for t in tasks
        if t.get("due_date") is not None
        and t["due_date"] < now
        and t["status"] != "done"
    ]


def activity_counts_by_action(activities):
    return dict(Counter(a["action"] for a in activities))


def activity_counts_by_actor(activities):
    return dict(Counter(a["actor_id"] for a in activities))


def activity_counts_by_day(activities):
    by_day = defaultdict(int)
    for a in activities:
        by_day[a["timestamp"].date().isoformat()] += 1
    return dict(sorted(by_day.items()))


def invoice_totals_by_status(invoices):
    totals = defaultdict(int)
    for i in invoices:
        totals[i["status"]] += i["amount_cents"]
    return dict(totals)


def invoice_totals_by_month(invoices):
    by_month = defaultdict(int)
    for i in invoices:
        by_month[i["created_at"].strftime("%Y-%m")] += i["amount_cents"]
    return dict(sorted(by_month.items()))


def revenue_summary(invoices):
    by_status = defaultdict(list)
    for i in invoices:
        by_status[i["status"]].append(i)
    paid = by_status.get("paid", [])
    pending = by_status.get("pending", [])
    return {
        "paid_count": len(paid),
        "paid_cents": sum(i["amount_cents"] for i in paid),
        "pending_count": len(pending),
        "pending_cents": sum(i["amount_cents"] for i in pending),
        "total_invoices": len(invoices),
    }


def webhook_health_summary(deliveries):
    successes = sum(1 for d in deliveries if 200 <= d["status_code"] < 300)
    failures = sum(1 for d in deliveries if d["status_code"] >= 400)
    total = len(deliveries)
    avg_duration = sum(d["duration_ms"] for d in deliveries) / max(1, total)
    return {
        "total_deliveries": total,
        "success_count": successes,
        "failure_count": failures,
        "success_rate": _percent(successes, total),
        "avg_duration_ms": round(avg_duration, 1),
    }


def team_membership_counts(teams, memberships):
    per_team = Counter(m["team_id"] for m in memberships)
    return [
        {"team_id": t["id"], "name": t["name"], "member_count": per_team.get(t["id"], 0)}
        for t in teams
    ]


def project_activity_heatmap(activities, projects):
    by_task = defaultdict(lambda: defaultdict(int))
    for a in activities:
        if a.get("task_id") is None:
            continue
        by_task[a["task_id"]][a["timestamp"].date().isoformat()] += 1
    return {
        "lookup": {p["id"]: p["name"] for p in projects},
        "per_task": {k: dict(v) for k, v in by_task.items()},
    }


def notification_summary(notifications):
    unread = sum(1 for n in notifications if not n.get("read", False))
    by_type = Counter(n["type"] for n in notifications)
    return {
        "total": len(notifications),
        "unread": unread,
        "by_type": dict(by_type),
    }


def session_summary(sessions, now=None):
    now = now or datetime.now(timezone.utc)
    active = sum(1 for s in sessions if s["expires_at"] > now)
    distinct_users = {s["user_id"] for s in sessions}
    return {
        "total_sessions": len(sessions),
        "active_sessions": active,
        "distinct_users": len(distinct_users),
    }
