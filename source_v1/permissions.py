# ABOUTME: Permission checks for users, projects, teams, and organizations.
# ABOUTME: Pure functions — receive collections, return bool.

OWNER = "owner"
ADMIN = "admin"
MEMBER = "member"
VIEWER = "viewer"

ROLE_RANK = {VIEWER: 1, MEMBER: 2, ADMIN: 3, OWNER: 4}


def _rank(role):
    return ROLE_RANK.get(role, 0)


def user_is_org_owner(org, user_id):
    return org.get("owner_id") == user_id


def user_in_org(org, memberships, user_id):
    if user_is_org_owner(org, user_id):
        return True
    for m in memberships:
        if m["organization_id"] == org["id"] and m["user_id"] == user_id:
            return True
    return False


def user_role_in_team(memberships, team_id, user_id):
    for m in memberships:
        if m["team_id"] == team_id and m["user_id"] == user_id:
            return m.get("role", MEMBER)
    return None


def user_role_in_project(memberships, project_id, user_id):
    for m in memberships:
        if m["project_id"] == project_id and m["user_id"] == user_id:
            return m.get("role", MEMBER)
    return None


def user_can_view_project(project, memberships, user_id):
    if project.get("owner_id") == user_id:
        return True
    return user_role_in_project(memberships, project["id"], user_id) is not None


def user_can_edit_project(project, memberships, user_id):
    if project.get("owner_id") == user_id:
        return True
    role = user_role_in_project(memberships, project["id"], user_id)
    return role in (OWNER, ADMIN, MEMBER)


def user_can_admin_project(project, memberships, user_id):
    if project.get("owner_id") == user_id:
        return True
    role = user_role_in_project(memberships, project["id"], user_id)
    return role in (OWNER, ADMIN)


def user_can_delete_task(task, project, project_memberships, user_id):
    if task.get("created_by") == user_id:
        return True
    return user_can_admin_project(project, project_memberships, user_id)


def user_can_comment_on_task(project, memberships, user_id):
    return user_can_view_project(project, memberships, user_id)


def user_can_invite(project, memberships, user_id):
    return user_can_admin_project(project, memberships, user_id)


def user_can_manage_billing(org, user_id):
    return org.get("owner_id") == user_id


def user_can_create_webhook(org, memberships, user_id):
    if user_is_org_owner(org, user_id):
        return True
    for m in memberships:
        if m["organization_id"] == org["id"] and m["user_id"] == user_id:
            if m.get("role") in (OWNER, ADMIN):
                return True
    return False


def user_can_read_audit_log(org, user_id):
    return org.get("owner_id") == user_id


def user_has_min_role(memberships, scope_key, scope_id, user_id, min_role):
    needed = _rank(min_role)
    for m in memberships:
        if m.get(scope_key) == scope_id and m["user_id"] == user_id:
            if _rank(m.get("role", MEMBER)) >= needed:
                return True
    return False


def filter_projects_by_visibility(projects, project_memberships, user_id):
    visible = []
    for p in projects:
        if p["owner_id"] == user_id:
            visible.append(p)
            continue
        if any(m["project_id"] == p["id"] and m["user_id"] == user_id
               for m in project_memberships):
            visible.append(p)
    return visible


def filter_tasks_by_assignee(tasks, assignee_id):
    return [t for t in tasks if t.get("assignee_id") == assignee_id]
