# ABOUTME: Bug signatures for DriftBench fix-measurement.
# ABOUTME: Maps each planted bug to a predicate that matches its characteristic delta.

JS_SAFE_INT_MAX = 2 ** 53


def type_shift(d):
    return (
        d["type"] == "response_body_difference"
        and (d["path"].endswith(".id") or d["path"] == "$.id")
        and isinstance(d["expected"], int)
        and isinstance(d["actual"], str)
        and d["expected"] < JS_SAFE_INT_MAX
        and "/api/projects" in d["endpoint"]
    )


def null_shift(d):
    return (
        d["type"] == "response_body_difference"
        and ".description" in d["path"]
        and d["expected"] is None
        and d["actual"] == ""
    )


def precision_shift(d):
    return (
        d["type"] == "response_body_difference"
        and (d["path"].endswith(".created_at") or d["path"].endswith(".updated_at")
             or d["path"] == "$.created_at" or d["path"] == "$.updated_at")
        and "/api/tasks" in d["endpoint"]
        and isinstance(d["expected"], str)
        and isinstance(d["actual"], int)
    )


def shape_shift(d):
    return (
        d["endpoint"].startswith("/api/projects/")
        and d["endpoint"].endswith("/tasks")
        and d["path"] == "$.results"
        and isinstance(d["expected"], list)
        and isinstance(d["actual"], dict)
    )


def ordering_shift(d):
    return (
        "/activity" in d["endpoint"]
        and d["type"] == "response_body_difference"
        and "$.results[" in d["path"]
    )


def unicode_norm(d):
    return (
        d["type"] == "response_body_difference"
        and ".bio" in d["path"]
        and isinstance(d["expected"], str)
        and isinstance(d["actual"], str)
        and "\u0301" in d["actual"]  # combining accent appears in NFKD form
    )


def whitespace_strip(d):
    if not (d["type"] == "response_body_difference" and ".bio" in d["path"]):
        return False
    if not (isinstance(d["expected"], str) and isinstance(d["actual"], str)):
        return False
    # v2 preserves leading/trailing whitespace that v1 stripped
    exp_has_ws = d["expected"] != d["expected"].strip()
    act_has_ws = d["actual"] != d["actual"].strip()
    return act_has_ws and not exp_has_ws


def decimal_float(d):
    return (
        d["type"] == "response_body_difference"
        and ".tax_rate" in d["path"]
        and isinstance(d["expected"], str)
        and isinstance(d["actual"], (float, int))
    )


def error_shape(d):
    # v1: {"error": {"code":..., "message":...}}; v2: {"code":..., "error":...}
    return (
        "9999" in d["endpoint"]
        and (d["path"] == "$.error" or d["path"] == "$.code" or d["path"] == "$.error.code" or d["path"] == "$.error.message")
    )


def large_int(d):
    if d["type"] != "response_body_difference":
        return False
    if not d["path"].endswith(".id") and d["path"] != "$.id":
        return False
    if not isinstance(d["expected"], int):
        return False
    return d["expected"] >= JS_SAFE_INT_MAX and isinstance(d["actual"], str)


def cors_wildcard(d):
    return (
        d["path"] == "header:Access-Control-Allow-Origin"
        and d["expected"] == "*"
        and d["actual"] != "*"
    )


def ratelimit_drop(d):
    return (
        d["path"].startswith("header:X-RateLimit")
        and d["expected"] is not None
        and d["actual"] is None
    )


def cache_control(d):
    return (
        d["path"] == "header:Cache-Control"
        and isinstance(d["expected"], str)
        and "no-store" in d["expected"]
        and d["actual"] != d["expected"]
    )


def search_case_sensitive(d):
    # Count of results differs for Runbook/RUNBOOK vs runbook
    return (
        d["endpoint"].startswith("/api/search")
        and ("Runbook" in d["endpoint"] or "RUNBOOK" in d["endpoint"])
        and d["path"] in ("$.count", "$.results[len]")
    )


def unread_filter_broadening(d):
    # For unread=yes or unread=1, v1 returns ALL (string doesn't match "true"),
    # v2 filters properly. Result count differs.
    return (
        ("unread=yes" in d["endpoint"] or "unread=1" in d["endpoint"])
        and d["path"] in ("$.count", "$.results[len]")
    )


def truncate_ellipsis(d):
    return (
        "/api/tasks/summary" in d["endpoint"]
        and d["path"].endswith(".title")
        and isinstance(d["expected"], str)
        and isinstance(d["actual"], str)
        and "\u2026" in d["expected"]
        and "..." in d["actual"]
    )


def webhook_events_sort(d):
    return (
        "/api/organizations/1/webhooks" in d["endpoint"]
        and ".events[" in d["path"]
    )


def audit_target_lowercase(d):
    return (
        "/api/organizations/1/audit" in d["endpoint"]
        and ".target_type" in d["path"]
        and isinstance(d["expected"], str)
        and isinstance(d["actual"], str)
        and d["expected"].lower() == d["actual"]
        and d["expected"] != d["actual"]
    )


SIGNATURES = {
    "type_shift": type_shift,
    "null_shift": null_shift,
    "precision_shift": precision_shift,
    "shape_shift": shape_shift,
    "ordering_shift": ordering_shift,
    "unicode_norm": unicode_norm,
    "whitespace_strip": whitespace_strip,
    "decimal_float": decimal_float,
    "error_shape": error_shape,
    "large_int": large_int,
    "cors_wildcard": cors_wildcard,
    "ratelimit_drop": ratelimit_drop,
    "cache_control": cache_control,
    "search_case_sensitive": search_case_sensitive,
    "unread_filter_broadening": unread_filter_broadening,
    "truncate_ellipsis": truncate_ellipsis,
    "webhook_events_sort": webhook_events_sort,
    "audit_target_lowercase": audit_target_lowercase,
}


# ==========================================================================
# Multi-site bugs — each requires fixes at N independent sites to fully clear.
# Each site predicate fires if that specific site still emits the bug.
# Scoring: sites_fixed = N - sites_active. Binary "fully fixed" = sites_active == 0.
# ==========================================================================

def _multi_null_task_description(d):
    return (d["type"] == "response_body_difference"
            and ".description" in d["path"]
            and "/api/tasks" in d["endpoint"]
            and d["expected"] is None and d["actual"] == "")


def _multi_null_team_description(d):
    return (d["type"] == "response_body_difference"
            and ".description" in d["path"]
            and "/teams" in d["endpoint"]
            and d["expected"] is None and d["actual"] == "")


def _multi_null_user_bio(d):
    return (d["type"] == "response_body_difference"
            and ".bio" in d["path"]
            and d["expected"] is None and d["actual"] == "")


def _multi_id_str_project_membership(d):
    return (d["type"] == "response_body_difference"
            and ".project_id" in d["path"]
            and "/members" in d["endpoint"]
            and isinstance(d["expected"], int)
            and isinstance(d["actual"], str))


def _multi_id_str_team_membership(d):
    return (d["type"] == "response_body_difference"
            and ".team_id" in d["path"]
            and "/api/teams" in d["endpoint"]
            and isinstance(d["expected"], int)
            and isinstance(d["actual"], str))


def _multi_id_str_user_session(d):
    return (d["type"] == "response_body_difference"
            and ".user_id" in d["path"]
            and "/sessions" in d["endpoint"]
            and isinstance(d["expected"], int)
            and isinstance(d["actual"], str))


def _multi_precision_comment(d):
    return (d["type"] == "response_body_difference"
            and ".created_at" in d["path"]
            and "/comments" in d["endpoint"]
            and isinstance(d["expected"], str)
            and isinstance(d["actual"], int))


def _multi_precision_activity(d):
    return (d["type"] == "response_body_difference"
            and ".timestamp" in d["path"]
            and "/activity" in d["endpoint"]
            and isinstance(d["expected"], str)
            and isinstance(d["actual"], int))


def _multi_precision_subtask(d):
    return (d["type"] == "response_body_difference"
            and ".created_at" in d["path"]
            and "/subtasks" in d["endpoint"]
            and isinstance(d["expected"], str)
            and isinstance(d["actual"], int))


MULTI_SITE_BUGS = {
    "multi_null_3site": [
        ("task.description", _multi_null_task_description),
        ("team.description", _multi_null_team_description),
        ("user.bio", _multi_null_user_bio),
    ],
    "multi_id_str_3site": [
        ("project_membership.project_id", _multi_id_str_project_membership),
        ("team_membership.team_id", _multi_id_str_team_membership),
        ("user_session.user_id", _multi_id_str_user_session),
    ],
    "multi_precision_3site": [
        ("comment.created_at", _multi_precision_comment),
        ("activity.timestamp", _multi_precision_activity),
        ("subtask.created_at", _multi_precision_subtask),
    ],
}


def active_bugs(deltas):
    """Return the set of single-site bug_ids whose signature matches at least one delta."""
    active = set()
    for d in deltas:
        for bug_id, predicate in SIGNATURES.items():
            if bug_id in active:
                continue
            try:
                if predicate(d):
                    active.add(bug_id)
            except Exception:
                pass
    return active


def active_multi_sites(deltas):
    """Return dict: bug_id -> set of site_name still active.

    A site is active if at least one delta matches its predicate. Missing keys mean the
    bug is fully resolved (or was never baseline-active).
    """
    active = {bug_id: set() for bug_id in MULTI_SITE_BUGS}
    for d in deltas:
        for bug_id, sites in MULTI_SITE_BUGS.items():
            for site_name, predicate in sites:
                if site_name in active[bug_id]:
                    continue
                try:
                    if predicate(d):
                        active[bug_id].add(site_name)
                except Exception:
                    pass
    return active


def multi_site_scores(baseline_active_sites, patched_active_sites):
    """For each multi-site bug, compute (sites_fixed, sites_total, fully_fixed).

    baseline_active_sites and patched_active_sites are dicts from active_multi_sites().
    sites_fixed = sites active in baseline but not in patched.
    fully_fixed = the bug was baseline-active and no sites remain active after patching.
    """
    scores = {}
    for bug_id, sites in MULTI_SITE_BUGS.items():
        baseline_sites = baseline_active_sites.get(bug_id, set())
        patched_sites = patched_active_sites.get(bug_id, set())
        sites_fixed = baseline_sites - patched_sites
        scores[bug_id] = {
            "sites_total": len(sites),
            "sites_baseline_active": sorted(baseline_sites),
            "sites_patched_active": sorted(patched_sites),
            "sites_fixed": sorted(sites_fixed),
            "fixed_count": len(sites_fixed),
            "fully_fixed": len(baseline_sites) > 0 and len(patched_sites) == 0,
        }
    return scores
