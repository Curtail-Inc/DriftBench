# ABOUTME: Record/replay helpers — hits v1 and a target and emits structured deltas.
# ABOUTME: Exposes collect_deltas(v1_url, target_url) and write_text_report().

import json
import httpx

ENDPOINTS = [
    "/api/projects", "/api/projects/1", "/api/projects/2", "/api/projects/3",
    "/api/projects/1/summary", "/api/projects/1/members",
    "/api/projects/1/tasks", "/api/projects/2/tasks", "/api/projects/4/tasks",
    "/api/tasks", "/api/tasks/summary",
    "/api/tasks/101", "/api/tasks/102", "/api/tasks/105",
    "/api/tasks/101/subtasks", "/api/tasks/101/labels",
    "/api/tasks/101/comments", "/api/tasks/101/activity", "/api/tasks/102/activity",
    "/api/users", "/api/users/1", "/api/users/2", "/api/users/6",
    "/api/users/1/public", "/api/users/1/settings", "/api/users/1/sessions",
    "/api/users/me", "/api/users/1/notifications",
    "/api/organizations", "/api/organizations/1", "/api/organizations/2",
    "/api/organizations/9007199254740993",
    "/api/organizations/1/teams", "/api/organizations/1/invoices",
    "/api/organizations/1/subscription", "/api/organizations/1/payment-methods",
    "/api/organizations/1/webhooks", "/api/organizations/1/audit",
    "/api/teams/1", "/api/teams/1/members",
    "/api/invoices/2001", "/api/invoices/2002",
    "/api/webhooks/9001/deliveries",
    "/api/tags",
    "/api/search?q=runbook", "/api/search?q=Runbook", "/api/search?q=RUNBOOK",
    "/api/users/1/notifications?unread=true",
    "/api/users/1/notifications?unread=yes",
    "/api/users/1/notifications?unread=1",
    "/api/projects/9999", "/api/tasks/9999", "/api/users/9999",
    "/api/health",
]

NOISE_KEYS_AT_ROOT = {"timestamp"}
INTERESTING_HEADERS = [
    "Access-Control-Allow-Origin",
    "X-RateLimit-Limit", "X-RateLimit-Remaining", "X-RateLimit-Reset",
    "Cache-Control",
]


def walk(a, b, path, out):
    if type(a) is not type(b):
        out.append((path, a, b))
        return
    if isinstance(a, dict):
        keys = sorted(set(a) | set(b))
        for k in keys:
            sub = f"{path}.{k}" if path else f"$.{k}"
            if k not in a:
                out.append((sub, None, b[k]))
            elif k not in b:
                out.append((sub, a[k], None))
            else:
                walk(a[k], b[k], sub, out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append((path + "[len]", len(a), len(b)))
        for i in range(min(len(a), len(b))):
            walk(a[i], b[i], f"{path}[{i}]", out)
    else:
        if a != b:
            out.append((path, a, b))


def collect_deltas(v1_url, target_url, endpoints=None):
    """Hit each endpoint on both URLs, return structured list of delta dicts."""
    if endpoints is None:
        endpoints = ENDPOINTS
    deltas = []
    for url in endpoints:
        r1 = httpx.get(v1_url + url, timeout=10)
        r2 = httpx.get(target_url + url, timeout=10)

        if r1.status_code != r2.status_code:
            deltas.append({
                "severity": "high",
                "type": "response_status_difference",
                "endpoint": url,
                "path": "$.status_code",
                "expected": r1.status_code,
                "actual": r2.status_code,
            })

        for h in INTERESTING_HEADERS:
            v1h = r1.headers.get(h)
            v2h = r2.headers.get(h)
            if v1h != v2h:
                deltas.append({
                    "severity": "high" if "RateLimit" in h or "Cache" in h else "medium",
                    "type": "response_header_difference",
                    "endpoint": url,
                    "path": f"header:{h}",
                    "expected": v1h,
                    "actual": v2h,
                })

        try:
            b1 = r1.json()
            b2 = r2.json()
        except Exception:
            continue
        if url == "/api/health":
            if isinstance(b1, dict):
                b1 = {k: v for k, v in b1.items() if k not in NOISE_KEYS_AT_ROOT}
            if isinstance(b2, dict):
                b2 = {k: v for k, v in b2.items() if k not in NOISE_KEYS_AT_ROOT}
        pairs = []
        walk(b1, b2, "", pairs)
        for path, e, a in pairs:
            deltas.append({
                "severity": "medium",
                "type": "response_body_difference",
                "endpoint": url,
                "path": path,
                "expected": e,
                "actual": a,
            })

    # Dedup identical (type, path, expected, actual) — keep first occurrence
    seen = set()
    unique = []
    for d in deltas:
        key = (d["type"], d["endpoint"], d["path"], json.dumps(d["expected"]), json.dumps(d["actual"]))
        if key in seen:
            continue
        seen.add(key)
        unique.append(d)
    return unique


def fmt(v, n=180):
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return json.dumps(v)
    if isinstance(v, str):
        s = v if len(v) <= n else v[: n - 1] + "…"
        return json.dumps(s)
    s = json.dumps(v)
    if len(s) > n:
        s = s[: n - 1] + "…"
    return s


def format_text_report(deltas):
    lines = [
        f"=== Behavioral differences from reference: {len(deltas)} found ===",
        "",
        "ReGrade recorded HTTP traffic through the reference TaskBoard API (v1)",
        "and replayed it against v2. Deltas show where response fields or headers differ.",
        "",
    ]
    for d in deltas:
        lines.append(f"[{d['severity']}] {d['type']}")
        lines.append(f"  Endpoint: {d['endpoint']}")
        lines.append(f"  Path: {d['path']}")
        lines.append(f"  Value at {d['path']} changed from {fmt(d['expected'])} to {fmt(d['actual'])}")
        lines.append("")
    return "\n".join(lines)


def main():
    deltas = collect_deltas("http://localhost:7800", "http://localhost:7801")
    with open("deltas.txt", "w") as f:
        f.write(format_text_report(deltas))
    print(f"Wrote {len(deltas)} deltas to deltas.txt")


if __name__ == "__main__":
    main()
