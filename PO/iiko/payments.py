from typing import Any, Dict, List
from .http import http_post, log


def get_payment_types(token: str, organization_id: str) -> List[Dict[str, Any]]:
    log("[paytypes] Fetching payment types...")
    resp = http_post(
        "/api/1/payment_types",
        {"organizationIds": [organization_id]},
        token=token,
    )
    items = resp.get("paymentTypes") or resp.get("items") or []
    for it in items[:10]:
        log(f"[paytypes] • id={it.get('id')} name={it.get('name')} kind={it.get('paymentTypeKind') or it.get('kind')}")
    return items


def get_tips_types(token: str, organization_id: str) -> List[Dict[str, Any]]:
    log("[tips] Fetching tips types...")
    resp = http_post(
        "/api/1/tips_types",
        {"organizationIds": [organization_id]},
        token=token,
    )
    items = resp.get("tipsTypes") or resp.get("items") or []
    for it in items[:10]:
        log(f"[tips] • id={it.get('id')} name={it.get('name')}")
    return items

