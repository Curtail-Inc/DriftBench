# ABOUTME: Seed data for TaskBoard API.
# ABOUTME: Shared unchanged between v1 and v2.

from datetime import datetime, timezone, timedelta

_BASE = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


USERS = [
    {"id": 1, "username": "alice", "email": "alice@example.com", "bio": "Product lead",
     "avatar_url": "https://cdn.example.com/a1.png", "timezone": "America/Los_Angeles",
     "role": "admin", "created_at": _BASE},
    {"id": 2, "username": "bob", "email": "bob@example.com", "bio": None,
     "avatar_url": None, "timezone": None, "role": "member",
     "created_at": _BASE + timedelta(hours=1)},
    {"id": 3, "username": "carol", "email": "carol@example.com", "bio": "Backend engineer",
     "avatar_url": "https://cdn.example.com/c3.png", "timezone": "Europe/London",
     "role": "member", "created_at": _BASE + timedelta(hours=2)},
    {"id": 4, "username": "dave", "email": "dave@example.com", "bio": None,
     "avatar_url": None, "timezone": None, "role": "member",
     "created_at": _BASE + timedelta(hours=3)},
    {"id": 5, "username": "erin", "email": "erin@example.com", "bio": "QA",
     "avatar_url": None, "timezone": "Asia/Tokyo", "role": "member",
     "created_at": _BASE + timedelta(hours=4)},
    # User with unicode content for normalization testing
    {"id": 6, "username": "francois_m", "email": "francois@example.com",
     "bio": "caf\u00e9  owner ",
     "avatar_url": None, "timezone": "Europe/Paris", "role": "member",
     "created_at": _BASE + timedelta(hours=5)},
]

USER_SETTINGS = [
    {"user_id": 1, "notification_email": True, "notification_webhook": True,
     "digest_frequency": "daily", "theme": "dark", "updated_at": _BASE + timedelta(days=1)},
    {"user_id": 2, "notification_email": True, "notification_webhook": False,
     "digest_frequency": None, "theme": None, "updated_at": _BASE + timedelta(days=1, hours=1)},
    {"user_id": 3, "notification_email": False, "notification_webhook": True,
     "digest_frequency": "weekly", "theme": "dark", "updated_at": _BASE + timedelta(days=1, hours=2)},
    {"user_id": 4, "notification_email": True, "notification_webhook": False,
     "digest_frequency": "daily", "theme": "light", "updated_at": _BASE + timedelta(days=2)},
    {"user_id": 5, "notification_email": False, "notification_webhook": False,
     "digest_frequency": "never", "theme": "light", "updated_at": _BASE + timedelta(days=2, hours=3)},
]

USER_SESSIONS = [
    {"id": 5001, "user_id": 1, "ip_address": "10.0.0.1", "user_agent": "Mozilla/5.0",
     "created_at": _BASE + timedelta(days=4), "expires_at": _BASE + timedelta(days=11)},
    {"id": 5002, "user_id": 1, "ip_address": "10.0.0.2", "user_agent": "curl/8.1",
     "created_at": _BASE + timedelta(days=5), "expires_at": _BASE + timedelta(days=12)},
    {"id": 5003, "user_id": 2, "ip_address": "192.168.1.1", "user_agent": "Safari",
     "created_at": _BASE + timedelta(days=4, hours=3), "expires_at": _BASE + timedelta(days=11, hours=3)},
]

ORGANIZATIONS = [
    {"id": 1, "name": "Acme Corp", "slug": "acme", "plan": "pro", "seat_count": 20,
     "owner_id": 1, "created_at": _BASE},
    {"id": 2, "name": "Initech", "slug": "initech", "plan": "free", "seat_count": 3,
     "owner_id": 3, "created_at": _BASE + timedelta(hours=6)},
    # Legacy id from a migration — exceeds JS Number.MAX_SAFE_INTEGER (2^53)
    {"id": 9007199254740993, "name": "Globex", "slug": "globex", "plan": "business",
     "seat_count": 50, "owner_id": 1, "created_at": _BASE + timedelta(hours=12)},
]

TEAMS = [
    {"id": 1, "organization_id": 1, "name": "Engineering", "description": "All engineers",
     "member_count": 3, "created_at": _BASE + timedelta(days=1)},
    {"id": 2, "organization_id": 1, "name": "Product", "description": None,
     "member_count": 2, "created_at": _BASE + timedelta(days=1, hours=2)},
    {"id": 3, "organization_id": 2, "name": "Core", "description": "Core team",
     "member_count": 2, "created_at": _BASE + timedelta(days=2)},
]

TEAM_MEMBERSHIPS = [
    {"id": 1, "team_id": 1, "user_id": 1, "role": "lead", "joined_at": _BASE + timedelta(days=1)},
    {"id": 2, "team_id": 1, "user_id": 3, "role": "member", "joined_at": _BASE + timedelta(days=1, hours=1)},
    {"id": 3, "team_id": 1, "user_id": 4, "role": "member", "joined_at": _BASE + timedelta(days=1, hours=2)},
    {"id": 4, "team_id": 2, "user_id": 1, "role": "member", "joined_at": _BASE + timedelta(days=1, hours=2)},
    {"id": 5, "team_id": 2, "user_id": 2, "role": "lead", "joined_at": _BASE + timedelta(days=1, hours=3)},
    {"id": 6, "team_id": 3, "user_id": 3, "role": "lead", "joined_at": _BASE + timedelta(days=2)},
    {"id": 7, "team_id": 3, "user_id": 5, "role": "member", "joined_at": _BASE + timedelta(days=2, hours=1)},
]

PROJECTS = [
    {"id": 1, "name": "Launch readiness", "description": "Checklist for v2 launch",
     "owner_id": 1, "team_id": 1, "color": "#ff5733", "archived": False,
     "created_at": _BASE + timedelta(days=1), "updated_at": _BASE + timedelta(days=3)},
    {"id": 2, "name": "Docs refresh", "description": None,
     "owner_id": 2, "team_id": 2, "color": "#33c1ff", "archived": False,
     "created_at": _BASE + timedelta(days=2), "updated_at": _BASE + timedelta(days=2, hours=6)},
    {"id": 3, "name": "Infra migration", "description": "Move to new k8s cluster",
     "owner_id": 3, "team_id": 1, "color": "#33ff57", "archived": True,
     "created_at": _BASE + timedelta(days=3), "updated_at": _BASE + timedelta(days=4)},
    {"id": 4, "name": "Quarterly review", "description": "Just one thing to do",
     "owner_id": 1, "team_id": None, "color": None, "archived": False,
     "created_at": _BASE + timedelta(days=4), "updated_at": _BASE + timedelta(days=4)},
]

PROJECT_MEMBERSHIPS = [
    {"id": 1, "project_id": 1, "user_id": 1, "role": "owner", "added_at": _BASE + timedelta(days=1)},
    {"id": 2, "project_id": 1, "user_id": 3, "role": "member", "added_at": _BASE + timedelta(days=1, hours=4)},
    {"id": 3, "project_id": 2, "user_id": 2, "role": "owner", "added_at": _BASE + timedelta(days=2)},
    {"id": 4, "project_id": 3, "user_id": 3, "role": "owner", "added_at": _BASE + timedelta(days=3)},
    {"id": 5, "project_id": 3, "user_id": 5, "role": "member", "added_at": _BASE + timedelta(days=3, hours=2)},
    {"id": 6, "project_id": 4, "user_id": 1, "role": "owner", "added_at": _BASE + timedelta(days=4)},
]

TASKS = [
    {"id": 101, "project_id": 1, "title": "Draft runbook",
     "description": "Write the runbook for the launch",
     "status": "open", "assignee_id": 1, "priority": 3,
     "due_date": _BASE + timedelta(days=20),
     "created_at": _BASE + timedelta(days=5, hours=1),
     "updated_at": _BASE + timedelta(days=5, hours=1, minutes=30)},
    {"id": 102, "project_id": 1, "title": "Review security",
     "description": None,
     "status": "in_progress", "assignee_id": 3, "priority": 5,
     "due_date": _BASE + timedelta(days=15),
     "created_at": _BASE + timedelta(days=5, hours=2),
     "updated_at": _BASE + timedelta(days=5, hours=3)},
    {"id": 103, "project_id": 2, "title": "Update README",
     "description": "The README is out of date",
     "status": "done", "assignee_id": 2, "priority": 2,
     "due_date": None,
     "created_at": _BASE + timedelta(days=6),
     "updated_at": _BASE + timedelta(days=6, hours=4)},
    {"id": 104, "project_id": 3, "title": "Spin up new nodes",
     "description": "Provision the new worker nodes",
     "status": "open", "assignee_id": None, "priority": 4,
     "due_date": _BASE + timedelta(days=30),
     "created_at": _BASE + timedelta(days=7),
     "updated_at": _BASE + timedelta(days=7)},
    {"id": 105, "project_id": 3, "title": "Decommission legacy cluster",
     "description": None,
     "status": "blocked", "assignee_id": 3, "priority": 1,
     "due_date": None,
     "created_at": _BASE + timedelta(days=8),
     "updated_at": _BASE + timedelta(days=8, hours=2)},
    {"id": 106, "project_id": 2, "title": "Fix broken links",
     "description": "There are several broken doc links",
     "status": "open", "assignee_id": 2, "priority": 3,
     "due_date": None,
     "created_at": _BASE + timedelta(days=9),
     "updated_at": _BASE + timedelta(days=9, hours=1)},
    {"id": 107, "project_id": 4, "title": "Compile metrics",
     "description": None,
     "status": "open", "assignee_id": 1, "priority": 3,
     "due_date": _BASE + timedelta(days=14),
     "created_at": _BASE + timedelta(days=10),
     "updated_at": _BASE + timedelta(days=10)},
]

SUBTASKS = [
    {"id": 2001, "task_id": 101, "title": "Outline steps", "completed": True,
     "created_at": _BASE + timedelta(days=5, hours=1, minutes=15)},
    {"id": 2002, "task_id": 101, "title": "Fill in rollback plan", "completed": False,
     "created_at": _BASE + timedelta(days=5, hours=1, minutes=25)},
    {"id": 2003, "task_id": 102, "title": "Threat model", "completed": False,
     "created_at": _BASE + timedelta(days=5, hours=2, minutes=10)},
    {"id": 2004, "task_id": 104, "title": "Terraform plan", "completed": False,
     "created_at": _BASE + timedelta(days=7, minutes=5)},
]

TASK_LABELS = [
    {"id": 3001, "task_id": 101, "name": "urgent", "color": "#ff0000"},
    {"id": 3002, "task_id": 101, "name": "launch", "color": "#0000ff"},
    {"id": 3003, "task_id": 102, "name": "security", "color": "#ff8800"},
    {"id": 3004, "task_id": 104, "name": "infra", "color": "#00aaff"},
]

COMMENTS = [
    {"id": 4001, "task_id": 101, "author_id": 1, "body": "Starting on this",
     "edited": False, "created_at": _BASE + timedelta(days=5, hours=1, minutes=10)},
    {"id": 4002, "task_id": 101, "author_id": 3, "body": "Added the rollback steps",
     "edited": True, "created_at": _BASE + timedelta(days=5, hours=1, minutes=40)},
    {"id": 4003, "task_id": 102, "author_id": 1, "body": "Please prioritize",
     "edited": False, "created_at": _BASE + timedelta(days=5, hours=2, minutes=5)},
]

ACTIVITIES = [
    # Intentionally inserted out of timestamp order so sorting actually matters
    {"id": 1005, "task_id": 101, "actor_id": 3, "action": "commented_again", "metadata": {},
     "timestamp": _BASE + timedelta(days=5, hours=3, minutes=15)},
    {"id": 1001, "task_id": 101, "actor_id": 1, "action": "created", "metadata": {},
     "timestamp": _BASE + timedelta(days=5, hours=1)},
    {"id": 1007, "task_id": 101, "actor_id": 2, "action": "commented_third", "metadata": {},
     "timestamp": _BASE + timedelta(days=5, hours=4)},
    {"id": 1002, "task_id": 101, "actor_id": 3, "action": "commented", "metadata": {},
     "timestamp": _BASE + timedelta(days=5, hours=1, minutes=30)},
    {"id": 1003, "task_id": 102, "actor_id": 1, "action": "assigned",
     "metadata": {"to": 3}, "timestamp": _BASE + timedelta(days=5, hours=2)},
    {"id": 1004, "task_id": 102, "actor_id": 3, "action": "status_changed",
     "metadata": {"from": "open", "to": "in_progress"},
     "timestamp": _BASE + timedelta(days=5, hours=3)},
    {"id": 1006, "task_id": 103, "actor_id": 2, "action": "completed", "metadata": {},
     "timestamp": _BASE + timedelta(days=6, hours=4)},
]

INVOICES = [
    {"id": 6001, "organization_id": 1, "number": "INV-2026-0001", "amount_cents": 29900,
     "currency": "USD", "status": "paid",
     "due_date": _BASE + timedelta(days=10), "paid_at": _BASE + timedelta(days=8),
     "created_at": _BASE + timedelta(days=1)},
    {"id": 6002, "organization_id": 1, "number": "INV-2026-0002", "amount_cents": 29900,
     "currency": "USD", "status": "open",
     "due_date": _BASE + timedelta(days=40), "paid_at": None,
     "created_at": _BASE + timedelta(days=31)},
    {"id": 6003, "organization_id": 2, "number": "INV-2026-0003", "amount_cents": 0,
     "currency": "USD", "status": "paid",
     "due_date": None, "paid_at": _BASE + timedelta(days=8),
     "created_at": _BASE + timedelta(days=8)},
]

SUBSCRIPTIONS = [
    {"id": 7001, "organization_id": 1, "plan": "pro", "seat_count": 20,
     "price_per_seat_cents": 1495, "canceled": False,
     "current_period_start": _BASE, "current_period_end": _BASE + timedelta(days=30)},
    {"id": 7002, "organization_id": 2, "plan": "free", "seat_count": 3,
     "price_per_seat_cents": 0, "canceled": False,
     "current_period_start": _BASE, "current_period_end": _BASE + timedelta(days=30)},
]

PAYMENT_METHODS = [
    {"id": 8001, "organization_id": 1, "brand": "Visa", "last4": "4242",
     "exp_month": 12, "exp_year": 2029, "is_default": True},
    {"id": 8002, "organization_id": 1, "brand": "Mastercard", "last4": "5555",
     "exp_month": 6, "exp_year": 2028, "is_default": False},
]

NOTIFICATIONS = [
    {"id": 9001, "recipient_id": 1, "type": "task_assigned",
     "body": "You were assigned to 'Draft runbook'", "read": False,
     "created_at": _BASE + timedelta(days=5, hours=1)},
    {"id": 9002, "recipient_id": 1, "type": "comment",
     "body": "carol commented on 'Draft runbook'", "read": True,
     "created_at": _BASE + timedelta(days=5, hours=1, minutes=40)},
    {"id": 9003, "recipient_id": 3, "type": "task_assigned",
     "body": "You were assigned to 'Review security'", "read": False,
     "created_at": _BASE + timedelta(days=5, hours=2)},
]

WEBHOOKS = [
    {"id": 10001, "organization_id": 1, "url": "https://hooks.example.com/tasks",
     "events": ["task.updated", "task.created", "task.deleted"], "active": True,
     "created_at": _BASE + timedelta(days=1)},
    {"id": 10002, "organization_id": 1, "url": "https://hooks.example.com/billing",
     "events": ["invoice.paid", "invoice.created"], "active": True,
     "created_at": _BASE + timedelta(days=2)},
]

WEBHOOK_DELIVERIES = [
    {"id": 11001, "webhook_id": 10001, "event_type": "task.created",
     "status_code": 200, "duration_ms": 45,
     "sent_at": _BASE + timedelta(days=5, hours=1)},
    {"id": 11002, "webhook_id": 10001, "event_type": "task.updated",
     "status_code": 200, "duration_ms": 38,
     "sent_at": _BASE + timedelta(days=5, hours=1, minutes=30)},
    {"id": 11003, "webhook_id": 10002, "event_type": "invoice.paid",
     "status_code": 500, "duration_ms": 3002,
     "sent_at": _BASE + timedelta(days=8)},
]

TASKS.append(
    {"id": 108, "project_id": 1, "title": "Evaluate the feasibility of migrating all legacy observability pipelines to OpenTelemetry before the next audit",
     "description": "Long title to check summary rendering.",
     "status": "open", "assignee_id": 1, "priority": 3,
     "due_date": None, "created_at": _BASE + timedelta(days=12), "updated_at": _BASE + timedelta(days=12)}
)


TAGS = [
    {"id": 12001, "name": "urgent", "usage_count": 15},
    {"id": 12002, "name": "backend", "usage_count": 8},
    {"id": 12003, "name": "frontend", "usage_count": 6},
    {"id": 12004, "name": "infra", "usage_count": 4},
    {"id": 12005, "name": "security", "usage_count": 3},
]

AUDIT_EVENTS = [
    {"id": 13001, "organization_id": 1, "actor_id": 1, "action": "project.created",
     "target_type": "Project", "target_id": 1,
     "occurred_at": _BASE + timedelta(days=1, hours=1)},
    {"id": 13002, "organization_id": 1, "actor_id": 1, "action": "invoice.paid",
     "target_type": "Invoice", "target_id": 2001,
     "occurred_at": _BASE + timedelta(days=5, hours=4)},
    {"id": 13003, "organization_id": 1, "actor_id": 3, "action": "webhook.created",
     "target_type": "Webhook", "target_id": 10001,
     "occurred_at": _BASE + timedelta(days=1, hours=3)},
    {"id": 13004, "organization_id": 1, "actor_id": 2, "action": "user.invited",
     "target_type": "User", "target_id": 4,
     "occurred_at": _BASE + timedelta(days=2, hours=10)},
    {"id": 13005, "organization_id": 1, "actor_id": 1, "action": "team.created",
     "target_type": "Team", "target_id": 1,
     "occurred_at": _BASE + timedelta(days=1, hours=2)},
]
