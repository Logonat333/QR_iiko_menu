from typing import Any, Dict, List
from .http import http_post, log


def looks_like_uuid(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    parts = value.split("-")
    if len(parts) != 5:
        return False
    return all(all(c in "0123456789abcdefABCDEF" for c in p) for p in parts)


def normalize_order_types(resp: Dict[str, Any]) -> List[Dict[str, Any]]:
    if not isinstance(resp, dict):
        return []
    candidates: List[Dict[str, Any]] = []

    def collect_from_list(lst: List[Any]):
        for it in lst:
            if isinstance(it, dict):
                if looks_like_uuid(it.get("id")):
                    candidates.append({"id": it.get("id"), "name": it.get("name")})
                if isinstance(it.get("items"), list):
                    collect_from_list(it.get("items"))
                for _, v in it.items():
                    if isinstance(v, list):
                        collect_from_list(v)

    ot = resp.get("orderTypes")
    if isinstance(ot, list):
        collect_from_list(ot)
    elif isinstance(ot, dict):
        items = ot.get("items")
        if isinstance(items, list):
            collect_from_list(items)

    items_root = resp.get("items")
    if isinstance(items_root, list):
        collect_from_list(items_root)

    if not candidates:
        def walk(obj: Any):
            if isinstance(obj, dict):
                if looks_like_uuid(obj.get("id")):
                    candidates.append({"id": obj.get("id"), "name": obj.get("name")})
                for v in obj.values():
                    walk(v)
            elif isinstance(obj, list):
                for v in obj:
                    walk(v)
        walk(resp)

    uniq: Dict[str, Dict[str, Any]] = {}
    for c in candidates:
        cid = c.get("id")
        if cid and looks_like_uuid(cid) and cid not in uniq:
            uniq[cid] = c
    return list(uniq.values())


def get_order_types(token: str, organization_id: str) -> List[Dict[str, Any]]:
    log("[types] Fetching order types...")
    try:
        resp = http_post(
            "/api/1/order_types",
            {"organizationIds": [organization_id]},
            token=token,
        )
        types = normalize_order_types(resp)
        if types:
            log(f"[types] Found {len(types)} order type(s)")
            for t in types[:5]:
                log(f"[types] • id={t.get('id')} name={t.get('name')}")
            return types
    except Exception as e:
        log(f"[types] Primary endpoint failed: {e}")

    try:
        resp = http_post(
            "/api/1/deliveries/order_types",
            {"organizationIds": [organization_id]},
            token=token,
        )
        types = normalize_order_types(resp)
        log(f"[types] Found {len(types)} delivery order type(s)")
        for t in types[:5]:
            log(f"[types] • id={t.get('id')} name={t.get('name')}")
        return types
    except Exception as e:
        log(f"[types] Fallback endpoint failed: {e}")
        return []

