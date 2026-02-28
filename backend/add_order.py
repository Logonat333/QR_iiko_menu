#!/usr/bin/env python3
import sys
import argparse
from typing import Optional
import pathlib as _pathlib

# Ensure repository root (parent of backend/) is importable for `iiko` package
try:
    _ROOT = _pathlib.Path(__file__).resolve().parent
    for cand in (_ROOT, _ROOT.parent, _ROOT.parent / 'PO'):
        if (cand / 'iiko').exists():
            if str(cand) not in sys.path:
                sys.path.insert(0, str(cand))
            break
except Exception:
    pass

from iiko.http import log
from iiko.auth import get_access_token
from iiko.organizations import get_organizations
from iiko.menu import get_menu
from iiko.orders import add_order_items, get_command_status


def enrich_item(products, product_id: str, amount: float, price_override: Optional[float], size_id_override: Optional[str]) -> dict:
    price = price_override
    size_id = size_id_override
    if price is None or not size_id:
        for prod in products:
            if prod.get("id") == product_id:
                size_prices = prod.get("sizePrices") or prod.get("sizeprices")
                if isinstance(size_prices, list) and size_prices:
                    pick = None
                    for sp in size_prices:
                        if isinstance(sp, dict) and sp.get("isDefault"):
                            pick = sp
                            break
                    if not pick:
                        pick = size_prices[0]
                    if price is None:
                        p = pick.get("price")
                        if isinstance(p, (int, float)):
                            price = float(p)
                        elif isinstance(p, dict):
                            for key in ("value", "currentPrice", "amount", "price"):
                                val = p.get(key)
                                if isinstance(val, (int, float)):
                                    price = float(val)
                                    break
                    if not size_id:
                        size_id = pick.get("sizeId") or pick.get("sizeUuid")
                        if not size_id and isinstance(pick.get("size"), dict):
                            size_id = pick.get("size", {}).get("id") or pick.get("size", {}).get("uuid")
                else:
                    if price is None:
                        p = prod.get("price") or prod.get("defaultPrice")
                        if isinstance(p, (int, float)):
                            price = float(p)
                break

    item = {"type": "Product", "productId": product_id, "amount": float(amount)}
    if price is None:
        raise RuntimeError("Price is required by API for add_items. Specify --price or ensure menu provides a price.")
    item["price"] = float(price)
    if size_id:
        item["productSizeId"] = size_id
    try:
        import uuid as _uuid
        item["positionId"] = str(_uuid.uuid4())
    except Exception:
        pass
    return item


def main(argv):
    parser = argparse.ArgumentParser(description="Add items to an existing iiko table order")
    parser.add_argument("--order-id", required=True, help="Order ID (UUID)")
    parser.add_argument("--product-id", help="Product ID to add (UUID)")
    parser.add_argument("--amount", type=float, default=1.0, help="Quantity to add (default 1)")
    parser.add_argument("--price", type=float, help="Explicit price for add item")
    parser.add_argument("--size-id", help="Explicit productSizeId for add item")
    parser.add_argument("--org-id", dest="org_id_override", help="Explicit organizationId to use")
    parser.add_argument("--poll", action="store_true", help="Poll command status after add")
    parser.add_argument("--retry", type=int, default=0, help="Retry add_items for N seconds if POS not yet confirmed")
    parser.add_argument("--retry-interval", type=int, default=5, help="Seconds between retries (default 5)")
    args = parser.parse_args(argv)

    log("=== iiko Add Order Items ===")
    log(f"[init] Order: {args.order_id}")
    try:
        token = get_access_token()
        orgs = get_organizations(token)
        org = orgs[0] if isinstance(orgs, list) and orgs else orgs
        org_id = args.org_id_override or (org.get("id") if isinstance(org, dict) else org)
        if not org_id:
            raise RuntimeError(f"Unexpected organization format: {org}")
        log(f"[select] Organization: {org_id}")

        menu = get_menu(token, org_id)
        products = menu.get("products") or menu.get("items") or []

        target_pid = args.product_id or (products[0].get("id") if products else None)
        if not target_pid:
            raise RuntimeError("No productId provided and menu is empty.")
        item = enrich_item(products, target_pid, args.amount, args.price, args.size_id)

        from time import time as _now, sleep as _sleep
        start_ts = _now()
        last_err = None
        while True:
            corr, err = add_order_items(token, org_id, args.order_id, [item])
            last_err = err
            if corr:
                log("[add] Command accepted ✅")
                if args.poll:
                    for _ in range(20):
                        _sleep(2)
                        status = get_command_status(token, org_id, corr)
                        s = str(status)
                        if any(k in s for k in ["Completed", "Success", "Ok"]):
                            log("[add] Command completed ✅")
                            break
                    else:
                        log("[add] Command still in progress or unknown status")
                break
            if err == "TABLE_ORDER_FRONT_ID_ERROR" and args.retry > 0 and _now() - start_ts < args.retry:
                log(f"[add] POS not confirmed yet. Retrying in {args.retry_interval}s...")
                _sleep(max(1, args.retry_interval))
                continue
            else:
                if last_err:
                    log(f"[add] Add failed: {last_err}")
                break

        log("=== Done ===")
        return 0
    except Exception as e:
        log(f"[error] {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
