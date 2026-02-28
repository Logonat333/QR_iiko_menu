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
from iiko.orders import close_order, get_command_status


def main(argv):
    parser = argparse.ArgumentParser(description="Close iiko table order")
    parser.add_argument("--order-id", required=True, help="Order ID (UUID)")
    parser.add_argument("--need-receipt", action="store_true", help="Print paper receipt")
    parser.add_argument("--email", help="Send receipt info to email")
    parser.add_argument("--phone", help="Send receipt info to phone (sms)")
    parser.add_argument("--settlement-place", dest="settlement_place", help="Settlement place")
    parser.add_argument("--org-id", dest="org_id_override", help="Explicit organizationId to use")
    parser.add_argument("--poll", action="store_true", help="Poll command status after close")
    parser.add_argument("--retry", type=int, default=0, help="Retry close for N seconds if POS not confirmed")
    parser.add_argument("--retry-interval", type=int, default=5, help="Seconds between retries (default 5)")
    args = parser.parse_args(argv)

    log("=== iiko Close Order ===")
    log(f"[init] Order: {args.order_id}")
    try:
        token = get_access_token()
        orgs = get_organizations(token)
        org = orgs[0] if isinstance(orgs, list) and orgs else orgs
        org_id = args.org_id_override or (org.get("id") if isinstance(org, dict) else org)
        if not org_id:
            raise RuntimeError(f"Unexpected organization format: {org}")
        log(f"[select] Organization: {org_id}")

        from time import time as _now, sleep as _sleep
        start_ts = _now()
        last_err = None
        while True:
            corr, err = close_order(
                token,
                org_id,
                args.order_id,
                need_receipt=bool(args.need_receipt),
                email=args.email,
                phone=args.phone,
                settlement_place=args.settlement_place,
            )
            last_err = err
            if corr:
                log("[close] Command accepted ✅")
                if args.poll:
                    for _ in range(20):
                        _sleep(2)
                        status = get_command_status(token, org_id, corr)
                        s = str(status)
                        if any(k in s for k in ["Completed", "Success", "Ok"]):
                            log("[close] Command completed ✅")
                            break
                    else:
                        log("[close] Command still in progress or unknown status")
                break
            if err == "TABLE_ORDER_FRONT_ID_ERROR" and args.retry > 0 and _now() - start_ts < args.retry:
                log(f"[close] POS not confirmed yet. Retrying in {args.retry_interval}s...")
                _sleep(max(1, args.retry_interval))
                continue
            else:
                if last_err:
                    log(f"[close] Close failed: {last_err}")
                break

        log("=== Done ===")
        return 0
    except Exception as e:
        log(f"[error] {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
