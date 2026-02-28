from typing import Any, Dict, List
from .http import http_post, log


def get_organizations(token: str) -> List[Dict[str, Any]]:
    log("[orgs] Fetching organizations...")
    resp = http_post(
        "/api/1/organizations",
        {"returnAdditionalInfo": False, "includeDisabled": False},
        token=token,
    )
    orgs = resp.get("organizations") or resp.get("organizationsIds") or resp.get("organizations")
    if not orgs:
        orgs = resp.get("organizations")
    if not orgs:
        raise RuntimeError(f"Failed to parse organizations from: {resp}")
    log(f"[orgs] Found {len(orgs)} organization(s)")
    return orgs

