from typing import Any, Dict, List
from .http import http_post, log


def get_terminal_groups(token: str, organization_id: str) -> List[Dict[str, Any]]:
    log(f"[terms] Fetching terminal groups for org {organization_id}...")
    resp = http_post(
        "/api/1/terminal_groups",
        {"organizationIds": [organization_id], "returnDisabled": False},
        token=token,
    )
    raw = resp.get("terminalGroups") or []
    groups: List[Dict[str, Any]] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        if isinstance(entry.get("items"), list):
            groups.extend([g for g in entry.get("items", []) if isinstance(g, dict)])
        elif isinstance(entry.get("terminalGroups"), list):
            groups.extend([g for g in entry.get("terminalGroups", []) if isinstance(g, dict)])
        elif entry.get("id"):
            groups.append(entry)

    uniq = {}
    for g in groups:
        gid = g.get("id")
        if gid and gid not in uniq:
            uniq[gid] = g
    groups = list(uniq.values())

    log(f"[terms] Found {len(groups)} terminal group(s)")
    for g in groups[:5]:
        is_alive = g.get('isAlive') if isinstance(g.get('isAlive'), bool) else None
        suffix = f" isAlive={is_alive}" if is_alive is not None else ""
        log(f"[terms] • id={g.get('id')} name={g.get('name')}{suffix}")
    return groups
