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
from iiko.payments import get_payment_types, get_tips_types
from iiko.orders import add_order_payments, get_command_status


def choose_payment_type(payment_types, kind: Optional[str], name_substr: Optional[str]) -> Optional[str]:
    kind_l = (kind or "").lower()
    name_l = (name_substr or "").lower()
    for pt in payment_types:
        k = (pt.get("paymentTypeKind") or pt.get("kind") or "").lower()
        n = (pt.get("name") or "").lower()
        if (not kind_l or kind_l in k) and (not name_l or name_l in n):
            return pt.get("id")
    return None


def main(argv):
    parser = argparse.ArgumentParser(description="Add payments to an existing iiko table order")
    parser.add_argument("--order-id", required=True, help="Order ID (UUID)")
    parser.add_argument("--sum", type=float, required=True, help="Payment amount")
    parser.add_argument("--payment-type-id", help="Payment type ID (UUID)")
    parser.add_argument("--payment-type-kind", choices=["Cash", "Card", "External"], help="Search payment type by kind")
    parser.add_argument("--payment-type-name", help="Search payment type by name contains")
    parser.add_argument("--is-processed-externally", action="store_true", help="Mark as processed externally")
    parser.add_argument("--is-fiscalized-externally", action="store_true", help="Mark as fiscalized externally")
    parser.add_argument("--is-prepay", action="store_true", help="Mark as prepay")
    parser.add_argument("--card-number", dest="card_number", help="Card number (for Card kind)")
    parser.add_argument("--org-id", dest="org_id_override", help="Explicit organizationId to use")
    parser.add_argument("--tips-sum", type=float, help="Tips amount")
    parser.add_argument("--tips-type-id", help="Tips type ID (UUID)")
    parser.add_argument("--tips-payment-type-id", help="Tips payment type ID (UUID)")
    parser.add_argument("--poll", action="store_true", help="Poll command status after add")
    parser.add_argument("--retry", type=int, default=0, help="Retry add_payments for N seconds if POS not confirmed")
    parser.add_argument("--retry-interval", type=int, default=5, help="Seconds between retries (default 5)")
    args = parser.parse_args(argv)

    log("=== iiko Add Order Payments ===")
    log(f"[init] Order: {args.order_id}, sum={args.sum}")
    try:
        token = get_access_token()
        orgs = get_organizations(token)
        org = orgs[0] if isinstance(orgs, list) and orgs else orgs
        org_id = args.org_id_override or (org.get("id") if isinstance(org, dict) else org)
        if not org_id:
            raise RuntimeError(f"Unexpected organization format: {org}")
        log(f"[select] Organization: {org_id}")

        paytype_id = args.payment_type_id
        if not paytype_id:
            pts = get_payment_types(token, org_id)
            paytype_id = choose_payment_type(pts, args.payment_type_kind, args.payment_type_name)
            if not paytype_id:
                raise RuntimeError("Could not resolve payment type. Specify --payment-type-id or adjust kind/name filters.")

        payment = {
            "paymentTypeId": paytype_id,
            "paymentTypeKind": args.payment_type_kind or "",
            "sum": float(args.sum),
            "isProcessedExternally": bool(args.is_processed_externally),
        }
        if args.is_fiscalized_externally:
            payment["isFiscalizedExternally"] = True
        if args.is_prepay:
            payment["isPrepay"] = True
        if args.card_number:
            payment["number"] = args.card_number

        tips = None
        if args.tips_sum:
            tips_type_id = args.tips_type_id
            if not tips_type_id:
                tts = get_tips_types(token, org_id)
                tips_type_id = tts[0].get("id") if tts else None
            if not tips_type_id:
                log("[tips] No tips type resolved; skipping tips")
            else:
                tips_payment_type_id = args.tips_payment_type_id or paytype_id
                tips = [{
                    "tipsTypeId": tips_type_id,
                    "paymentTypeId": tips_payment_type_id,
                    "paymentTypeKind": args.payment_type_kind or "",
                    "sum": float(args.tips_sum),
                }]

        from time import time as _now, sleep as _sleep
        start_ts = _now()
        last_err = None
        while True:
            corr, err = add_order_payments(token, org_id, args.order_id, [payment], tips)
            last_err = err
            if corr:
                log("[pay] Command accepted ✅")
                if args.poll:
                    for _ in range(20):
                        _sleep(2)
                        status = get_command_status(token, org_id, corr)
                        s = str(status)
                        if any(k in s for k in ["Completed", "Success", "Ok"]):
                            log("[pay] Command completed ✅")
                            break
                    else:
                        log("[pay] Command still in progress or unknown status")
                break
            if err == "TABLE_ORDER_FRONT_ID_ERROR" and args.retry > 0 and _now() - start_ts < args.retry:
                log(f"[pay] POS not confirmed yet. Retrying in {args.retry_interval}s...")
                _sleep(max(1, args.retry_interval))
                continue
            else:
                if last_err:
                    log(f"[pay] Add payments failed: {last_err}")
                break

        log("=== Done ===")
        return 0
    except Exception as e:
        log(f"[error] {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
