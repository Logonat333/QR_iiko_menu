from typing import Any, Dict
from .http import http_post, log


def get_menu(token: str, organization_id: str) -> Dict[str, Any]:
    log(f"[menu] Fetching nomenclature (menu) for org {organization_id}...")
    resp = http_post(
        "/api/1/nomenclature",
        {"organizationId": organization_id},
        token=token,
    )
    items = resp.get("products") or resp.get("items") or []
    groups = resp.get("groups") or []
    log(f"[menu] Loaded {len(items)} items across {len(groups)} group(s)")
    return resp

