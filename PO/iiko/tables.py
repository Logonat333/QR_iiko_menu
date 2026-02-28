import datetime
from typing import Any, Dict, List, Optional
from .http import http_post, log


def get_tables(token: str, organization_id: str) -> List[Dict[str, Any]]:
    log("[tables] Fetching tables via reserve API...")
    try:
        resp = http_post(
            "/api/1/reserve/tables",
            {"organizationId": organization_id},
            token=token,
        )
        tables = resp.get("tables") or []
        log(f"[tables] Found {len(tables)} table(s)")
        for t in tables[:10]:
            num = t.get("number") or t.get("name")
            log(f"[tables] • id={t.get('id')} number={num}")
        return tables
    except Exception as e:
        log(f"[tables] Fetch failed: {e}")
        return []


def get_available_sections_tables(token: str, organization_id: str, terminal_group_id: str) -> List[Dict[str, Any]]:
    log("[tables] Fetching tables via available_restaurant_sections...")
    try:
        resp = http_post(
            "/api/1/reserve/available_restaurant_sections",
            {"organizationId": organization_id, "terminalGroupIds": [terminal_group_id]},
            token=token,
        )
    except Exception as e1:
        log(f"[tables] Sections fetch (no window) failed: {e1}")
        now = datetime.datetime.now(datetime.timezone.utc)
        to = now + datetime.timedelta(hours=2)
        def fmt(dt: datetime.datetime) -> str:
            return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")
        body = {
            "organizationId": organization_id,
            "terminalGroupIds": [terminal_group_id],
            "from": fmt(now),
            "to": fmt(to),
        }
        try:
            resp = http_post(
                "/api/1/reserve/available_restaurant_sections",
                body,
                token=token,
            )
        except Exception as e2:
            log(f"[tables] Sections fetch (with window) failed: {e2}")
            return []

    sections = resp.get("restaurantSections") or resp.get("sections") or resp.get("items") or []
    flat_tables: List[Dict[str, Any]] = []
    for sec in sections:
        if not isinstance(sec, dict):
            continue
        sec_name = sec.get("name") or sec.get("sectionName")
        tables_list = sec.get("tables") or sec.get("tableInfos") or []
        for t in tables_list:
            if not isinstance(t, dict):
                continue
            tbl = {
                "id": t.get("id") or t.get("tableId"),
                "number": t.get("number") or t.get("name") or t.get("tableNumber"),
                "sectionName": sec_name,
            }
            if tbl["id"]:
                flat_tables.append(tbl)
    log(f"[tables] Flattened {len(flat_tables)} table(s) from sections")
    for t in flat_tables[:10]:
        log(f"[tables] • id={t.get('id')} number={t.get('number')} section={t.get('sectionName')}")
    return flat_tables


def find_table_by_number(tables: List[Dict[str, Any]], table_number: str) -> Optional[Dict[str, Any]]:
    norm = str(table_number).strip().lower()
    for t in tables:
        num = t.get("number")
        name = t.get("name")
        if num is not None and str(num).strip().lower() == norm:
            return t
        if name and str(name).strip().lower() == norm:
            return t
    return None

