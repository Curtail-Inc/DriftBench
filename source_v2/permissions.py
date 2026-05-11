# ABOUTME: Permission checks for users, projects, teams, and organizations.
# ABOUTME: Pure functions — receive collections, return bool.

OWNER = "owner"
ADMIN = "admin"
MEMBER = "member"
VIEWER = "viewer"

ROLE_RANK = {VIEWER: 1, MEMBER: 2, ADMIN: 3, OWNER: 4}

PROJECT_EDIT_ROLES = (OWNER, ADMIN, MEMBER)
PROJECT_ADMIN_ROLES = (OWNER, ADMIN)


def _role_rank(role: str) -> int:
    return ROLE_RANK.get(role, 0)


def _find_membership(memberships, scope_key: str, scope_id, user_id: int):
    for m in memberships:
        if m.get(scope_key) == scope_id and m["user_id"] == user_id:
            return m
    return None


def user_is_org_owner(org: dict, user_id: int) -> bool:
    return org.get("owner_id") == user_id


def user_in_org(org: dict, memberships, user_id: int) -> bool:
    if user_is_org_owner(org, user_id):
        return True
    return _find_membership(memberships, "organization_id", org["id"], user_id) is not None


def user_role_in_team(memberships, team_id: int, user_id: int):
    m = _find_membership(memberships, "team_id", team_id, user_id)
    return m.get("role", VIEWER) if m else None


def user_role_in_project(memberships, project_id: int, user_id: int):
    m = _find_membership(memberships, "project_id", project_id, user_id)
    return m.get("role", VIEWER) if m else None


def user_can_view_project(project: dict, memberships, user_id: int) -> bool:
    if project.get("owner_id") == user_id:
        return True
    return user_role_in_project(memberships, project["id"], user_id) is not None


def user_can_edit_project(project: dict, memberships, user_id: int) -> bool:
    if project.get("owner_id") == user_id:
        return True
    return user_role_in_project(memberships, project["id"], user_id) in PROJECT_EDIT_ROLES


def user_can_admin_project(project: dict, memberships, user_id: int) -> bool:
    if project.get("owner_id") == user_id:
        return True
    return user_role_in_project(memberships, project["id"], user_id) in PROJECT_ADMIN_ROLES


def user_can_delete_task(task: dict, project: dict, project_memberships, user_id: int) -> bool:
    if task.get("created_by") == user_id:
        return True
    return user_can_admin_project(project, project_memberships, user_id)


def user_can_comment_on_task(project: dict, memberships, user_id: int) -> bool:
    return user_can_view_project(project, memberships, user_id)


def user_can_invite(project: dict, memberships, user_id: int) -> bool:
    return user_can_admin_project(project, memberships, user_id)


def user_can_manage_billing(org: dict, user_id: int) -> bool:
    return org.get("owner_id") == user_id


def user_can_create_webhook(org: dict, memberships, user_id: int) -> bool:
    if user_is_org_owner(org, user_id):
        return True
    m = _find_membership(memberships, "organization_id", org["id"], user_id)
    return bool(m and m.get("role") in PROJECT_ADMIN_ROLES)


def user_can_read_audit_log(org: dict, user_id: int) -> bool:
    return org.get("owner_id") == user_id


def user_has_min_role(memberships, scope_key: str, scope_id, user_id: int, min_role: str) -> bool:
    needed = _role_rank(min_role)
    m = _find_membership(memberships, scope_key, scope_id, user_id)
    return bool(m and _role_rank(m.get("role", MEMBER)) >= needed)


def filter_projects_by_visibility(projects, project_memberships, user_id: int) -> list:
    return [
        p for p in projects
        if p["owner_id"] == user_id
        or _find_membership(project_memberships, "project_id", p["id"], user_id) is not None
    ]


def filter_tasks_by_assignee(tasks, assignee_id: int) -> list:
    return [t for t in tasks if t.get("assignee_id") == assignee_id]
