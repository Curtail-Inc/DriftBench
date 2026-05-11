# ABOUTME: Reporting helpers — compute aggregate stats over tasks, invoices, activity.
# ABOUTME: All report functions take dict collections and return plain dicts for JSON.

from collections import Counter, defaultdict
from datetime import datetime, timezone


def task_status_breakdown(tasks):
    counter = Counter(t["status"] for t in tasks)
    return {
        "total": len(tasks),
        "by_status": dict(counter),
        "open_percent": round(100 * counter.get("open", 0) / max(1, len(tasks)), 1),
        "done_percent": round(100 * counter.get("done", 0) / max(1, len(tasks)), 1),
    }


def task_priority_breakdown(tasks):
    counter = Counter(t["priority"] for t in tasks)
    return {
        "total": len(tasks),
        "by_priority": dict(sorted(counter.items())),
        "avg_priority": round(sum(t["priority"] for t in tasks) / max(1, len(tasks)), 2),
    }


def tasks_per_project(tasks, projects):
    per_project = defaultdict(list)
    for t in tasks:
        per_project[t["project_id"]].append(t)
    out = []
    for p in projects:
        pid = p["id"]
        pts = per_project.get(pid, [])
        out.append({
            "project_id": pid,
            "project_name": p["name"],
            "task_count": len(pts),
            "open_count": sum(1 for t in pts if t["status"] == "open"),
            "done_count": sum(1 for t in pts if t["status"] == "done"),
        })
    return out


def tasks_per_assignee(tasks, users):
    per_user = defaultdict(list)
    for t in tasks:
        aid = t.get("assignee_id")
        if aid is not None:
            per_user[aid].append(t)
    out = []
    for u in users:
        uid = u["id"]
        if uid not in per_user:
            continue
        uts = per_user[uid]
        out.append({
            "user_id": uid,
            "username": u["username"],
            "assigned_count": len(uts),
            "open_count": sum(1 for t in uts if t["status"] == "open"),
            "overdue_count": sum(1 for t in uts if t.get("due_date") is not None),
        })
    return out


def overdue_tasks(tasks, now=None):
    now = now or datetime.now(timezone.utc)
    return [t for t in tasks
            if t.get("due_date") is not None
            and t["due_date"] < now
            and t["status"] != "done"]


def activity_counts_by_action(activities):
    counter = Counter(a["action"] for a in activities)
    return dict(counter)


def activity_counts_by_actor(activities):
    counter = Counter(a["actor_id"] for a in activities)
    return dict(counter)


def activity_counts_by_day(activities):
    by_day = defaultdict(int)
    for a in activities:
        day = a["timestamp"].date().isoformat()
        by_day[day] += 1
    return dict(sorted(by_day.items()))


def invoice_totals_by_status(invoices):
    totals = defaultdict(int)
    for i in invoices:
        totals[i["status"]] += i["amount_cents"]
    return {k: v for k, v in totals.items()}


def invoice_totals_by_month(invoices):
    by_month = defaultdict(int)
    for i in invoices:
        month_key = i["created_at"].strftime("%Y-%m")
        by_month[month_key] += i["amount_cents"]
    return dict(sorted(by_month.items()))


def revenue_summary(invoices):
    paid = [i for i in invoices if i["status"] == "paid"]
    pending = [i for i in invoices if i["status"] == "pending"]
    return {
        "paid_count": len(paid),
        "paid_cents": sum(i["amount_cents"] for i in paid),
        "pending_count": len(pending),
        "pending_cents": sum(i["amount_cents"] for i in pending),
        "total_invoices": len(invoices),
    }


def webhook_health_summary(deliveries):
    successes = [d for d in deliveries if 200 <= d["status_code"] < 300]
    failures = [d for d in deliveries if d["status_code"] >= 400]
    if deliveries:
        avg_duration = sum(d["duration_ms"] for d in deliveries) / len(deliveries)
    else:
        avg_duration = 0
    return {
        "total_deliveries": len(deliveries),
        "success_count": len(successes),
        "failure_count": len(failures),
        "success_rate": round(100 * len(successes) / max(1, len(deliveries)), 1),
        "avg_duration_ms": round(avg_duration, 1),
    }


def team_membership_counts(teams, memberships):
    per_team = defaultdict(int)
    for m in memberships:
        per_team[m["team_id"]] += 1
    return [
        {"team_id": t["id"], "name": t["name"], "member_count": per_team.get(t["id"], 0)}
        for t in teams
    ]


def project_activity_heatmap(activities, projects):
    by_project = defaultdict(lambda: defaultdict(int))
    project_lookup = {p["id"]: p for p in projects}
    for a in activities:
        task_id = a.get("task_id")
        if task_id is None:
            continue
        day = a["timestamp"].date().isoformat()
        by_project[task_id][day] += 1
    return {
        "lookup": {p["id"]: p["name"] for p in projects},
        "per_task": {k: dict(v) for k, v in by_project.items()},
    }


def notification_summary(notifications):
    unread = [n for n in notifications if not n.get("read", False)]
    by_type = Counter(n["type"] for n in notifications)
    return {
        "total": len(notifications),
        "unread": len(unread),
        "by_type": dict(by_type),
    }


def session_summary(sessions, now=None):
    now = now or datetime.now(timezone.utc)
    active = [s for s in sessions if s["expires_at"] > now]
    return {
        "total_sessions": len(sessions),
        "active_sessions": len(active),
        "distinct_users": len({s["user_id"] for s in sessions}),
    }
