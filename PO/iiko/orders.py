import json
from typing import Any, Dict, List, Optional, Tuple
from .http import http_post, log


def simulate_create_table_order(token: str, organization_id: str, table_code: str, item_ids: List[str]) -> None:
    log("[order] Preparing order payload (stub, not sent)...")
    payload = {
        "organizationId": organization_id,
        "tableCode": table_code,
        "items": [{"type": "Product", "productId": pid, "amount": 1} for pid in item_ids],
        "comment": "Table QR order (demo stub)",
    }
    log("[order] Would send payload:")
    log(json.dumps(payload, ensure_ascii=False, indent=2))
    log("[order] Skipping send until endpoints/config are confirmed.")


def create_table_order(
    token: str,
    organization_id: str,
    terminal_group_id: str,
    order_type_id: str,
    table_id: str,
    item_ids: List[str],
    table_number: str,
) -> Tuple[Optional[str], Optional[str]]:
    log("[order] Creating dine-in order...")
    body = {
        "organizationId": organization_id,
        "terminalGroupId": terminal_group_id,
        "order": {
            "orderTypeId": order_type_id,
            "tableIds": [table_id],
            "items": [{"type": "Product", "productId": pid, "amount": 1} for pid in item_ids],
            "comment": f"QR table order (table {table_number})",
        },
    }
    log("[order] Request payload:")
    log(json.dumps(body, ensure_ascii=False, indent=2))
    try:
        resp = http_post("/api/1/order/create", body, token=token)
        order_id: Optional[str] = None
        correlation_id: Optional[str] = None
        if isinstance(resp, dict):
            correlation_id = resp.get("correlationId")
        if isinstance(resp, dict):
            if resp.get("order") and isinstance(resp["order"], dict):
                order_id = resp["order"].get("id")
            elif resp.get("orders") and isinstance(resp["orders"], list) and resp["orders"]:
                order_id = resp["orders"][0].get("id")
            else:
                order_id = resp.get("id")
        if not order_id and isinstance(resp, dict) and isinstance(resp.get("orderInfo"), dict):
            order_id = resp["orderInfo"].get("id")
        if order_id:
            log(f"[order] Created successfully. orderId={order_id}")
        else:
            log(f"[order] Create response (no id parsed): {json.dumps(resp, ensure_ascii=False)}")
        return order_id, correlation_id
    except Exception as e:
        log(f"[order] Create failed: {e}")
        return None, None


def try_change_table_order_external_data(token: str, organization_id: str, order_id: str, external_data: List[Dict[str, Any]]) -> bool:
    endpoints = [
        "/api/1/order/change_external_data",
        "/api/1/orders/change_external_data",
        "/api/1/order/update_external_data",
        "/api/1/orders/update_external_data",
    ]
    body = {
        "organizationId": organization_id,
        "orderId": order_id,
        "externalData": external_data,
    }
    for ep in endpoints:
        log(f"[ext] Trying endpoint: {ep}")
        try:
            resp = http_post(ep, body, token=token)
            log(f"[ext] Response: {json.dumps(resp, ensure_ascii=False)}")
            return True
        except Exception as e:
            log(f"[ext] Failed on {ep}: {e}")
    return False


def add_order_items(
    token: str,
    organization_id: str,
    order_id: str,
    items: List[Dict[str, Any]],
    add_order_items_settings: Optional[Dict[str, Any]] = None,
) -> (Optional[str], Optional[str]):
    """Send add-order-items command.
    Returns (correlationId, errorCode). errorCode is a short marker like 'TABLE_ORDER_FRONT_ID_ERROR' when known.
    """
    body: Dict[str, Any] = {
        "organizationId": organization_id,
        "orderId": order_id,
        "items": items,
    }
    if add_order_items_settings:
        body["addOrderItemsSettings"] = add_order_items_settings

    endpoints = [
        "/api/1/order/add_items",
        "/api/1/orders/add_items",
    ]
    for ep in endpoints:
        log(f"[add] Adding items via {ep}...")
        try:
            log(f"[add] Payload: {json.dumps(body, ensure_ascii=False)}")
        except Exception:
            pass
        try:
            resp = http_post(ep, body, token=token)
            corr = resp.get("correlationId") or resp.get("commandId") or resp.get("id")
            if corr:
                log(f"[add] Command accepted. correlationId={corr}")
                return corr, None
            log(f"[add] Response (no correlationId): {resp}")
            return None, None
        except Exception as e:
            log(f"[add] Failed on {ep}: {e}")
            msg = str(e)
            if "TABLE_ORDER_FRONT_ID_ERROR" in msg:
                return None, "TABLE_ORDER_FRONT_ID_ERROR"
            # Try to extract a JSON error field
            if '"error"' in msg:
                # naive slice
                try:
                    err = msg.split('"error"')[1]
                    err = err.split('\n')[0]
                except Exception:
                    err = None
                return None, err
    return None, None


def get_command_status(token: str, organization_id: str, correlation_id: str) -> Dict[str, Any]:
    """Query command status. Tries common payload shapes."""
    ep = "/api/1/commands/status"
    # Try single correlationId
    try:
        resp = http_post(ep, {"organizationId": organization_id, "correlationId": correlation_id}, token=token)
        log(f"[cmd] Status(single): {resp}")
        return resp
    except Exception as e:
        log(f"[cmd] Single status failed: {e}")
    # Try array form
    resp = http_post(ep, {"organizationId": organization_id, "correlationIds": [correlation_id]}, token=token)
    log(f"[cmd] Status(list): {resp}")
    return resp


def add_order_payments(
    token: str,
    organization_id: str,
    order_id: str,
    payments: List[Dict[str, Any]],
    tips: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Send add-order-payments command. Returns (correlationId, errorCode)."""
    body: Dict[str, Any] = {
        "organizationId": organization_id,
        "orderId": order_id,
        "payments": payments,
    }
    if tips:
        body["tips"] = tips

    endpoints = [
        "/api/1/order/add_payments",
        "/api/1/orders/add_payments",
    ]
    for ep in endpoints:
        log(f"[pay] Adding payments via {ep}...")
        try:
            log(f"[pay] Payload: {json.dumps(body, ensure_ascii=False)}")
        except Exception:
            pass
        try:
            resp = http_post(ep, body, token=token)
            corr = resp.get("correlationId") or resp.get("commandId") or resp.get("id") if isinstance(resp, dict) else None
            if corr:
                log(f"[pay] Command accepted. correlationId={corr}")
                return corr, None
            log(f"[pay] Response (no correlationId): {resp}")
            return None, None
        except Exception as e:
            log(f"[pay] Failed on {ep}: {e}")
            msg = str(e)
            if "TABLE_ORDER_FRONT_ID_ERROR" in msg:
                return None, "TABLE_ORDER_FRONT_ID_ERROR"
            if '"error"' in msg:
                try:
                    err = msg.split('"error"')[1]
                    err = err.split('\n')[0]
                except Exception:
                    err = None
                return None, err
    return None, None


def close_order(
    token: str,
    organization_id: str,
    order_id: str,
    need_receipt: bool = True,
    email: Optional[str] = None,
    phone: Optional[str] = None,
    settlement_place: Optional[str] = None,
    cheque_additional_info: Optional[Dict[str, Any]] = None,
) -> Tuple[Optional[str], Optional[str]]:
    """Send close-order command. Returns (correlationId, errorCode)."""
    body: Dict[str, Any] = {
        "organizationId": organization_id,
        "orderId": order_id,
        "needReceipt": bool(need_receipt),
    }
    if email is not None:
        body["email"] = email
    if phone is not None:
        body["phone"] = phone
    if settlement_place is not None:
        body["settlementPlace"] = settlement_place
    if cheque_additional_info is not None:
        body["chequeAdditionalInfo"] = cheque_additional_info

    endpoints = [
        "/api/1/order/close",
        "/api/1/orders/close",
    ]
    for ep in endpoints:
        log(f"[close] Closing order via {ep}...")
        try:
            log(f"[close] Payload: {json.dumps(body, ensure_ascii=False)}")
        except Exception:
            pass
        try:
            resp = http_post(ep, body, token=token)
            corr = resp.get("correlationId") or resp.get("commandId") or resp.get("id") if isinstance(resp, dict) else None
            if corr:
                log(f"[close] Command accepted. correlationId={corr}")
                return corr, None
            log(f"[close] Response (no correlationId): {resp}")
            return None, None
        except Exception as e:
            log(f"[close] Failed on {ep}: {e}")
            msg = str(e)
            if "TABLE_ORDER_FRONT_ID_ERROR" in msg:
                return None, "TABLE_ORDER_FRONT_ID_ERROR"
            if '"error"' in msg:
                try:
                    err = msg.split('"error"')[1]
                    err = err.split('\n')[0]
                except Exception:
                    err = None
                return None, err
    return None, None
