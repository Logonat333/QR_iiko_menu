import json
import ssl
import urllib.request
import urllib.error
from typing import Any, Dict, Optional

from .config import API_BASE


def log(msg: str) -> None:
    print(msg, flush=True)


def http_post(path: str, body: Dict[str, Any], token: Optional[str] = None, timeout: int = 30) -> Dict[str, Any]:
    url = f"{API_BASE}{path}"
    data = json.dumps(body).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    ctx = ssl.create_default_context()
    try:
        log(f"[http] POST {url}")
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            payload = resp.read()
            if not payload:
                log(f"[http] <- {path} 204/empty")
                return {}
            text = payload.decode("utf-8")
            try:
                data = json.loads(text)
            except Exception:
                data = {"_raw": text[:800]}
            # Compact preview for logs (truncate to keep console readable)
            preview = text[:800].replace("\n", " ")
            log(f"[http] <- {path} OK {len(payload)}b: {preview}")
            return data
    except ssl.SSLCertVerificationError:
        log("[net] SSL verification failed; retrying without verification (dev fallback)...")
        insecure_ctx = ssl._create_unverified_context()
        log(f"[http] POST {url} (insecure)")
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=insecure_ctx) as resp:
                payload = resp.read()
                if not payload:
                    log(f"[http] <- {path} 204/empty (insecure)")
                    return {}
                text = payload.decode("utf-8")
                try:
                    data = json.loads(text)
                except Exception:
                    data = {"_raw": text[:800]}
                preview = text[:800].replace("\n", " ")
                log(f"[http] <- {path} OK {len(payload)}b (insecure): {preview}")
                return data
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace") if hasattr(e, "read") else ""
            raise RuntimeError(f"HTTP {e.code} for {path}: {err_body}") from e
    except urllib.error.HTTPError as e:
        # Retry on 429 Too Many Requests with simple backoff
        if getattr(e, 'code', None) == 429:
            backoffs = [1, 2, 4]
            for b in backoffs:
                try:
                    log(f"[http] 429 received for {path}, retrying in {b}s ...")
                    import time as _t; _t.sleep(b)
                    with urllib.request.urlopen(req, timeout=timeout, context=ssl._create_unverified_context()) as resp:
                        payload = resp.read()
                        if not payload:
                            log(f"[http] <- {path} 204/empty (retry)")
                            return {}
                        text = payload.decode("utf-8")
                        try:
                            data = json.loads(text)
                        except Exception:
                            data = {"_raw": text[:800]}
                        preview = text[:800].replace("\n", " ")
                        log(f"[http] <- {path} OK {len(payload)}b (retry): {preview}")
                        return data
                except urllib.error.HTTPError as e2:
                    if getattr(e2, 'code', None) != 429:
                        err_body = e2.read().decode("utf-8", errors="replace") if hasattr(e2, "read") else ""
                        raise RuntimeError(f"HTTP {e2.code} for {path}: {err_body}") from e2
                    continue
        err_body = e.read().decode("utf-8", errors="replace") if hasattr(e, "read") else ""
        raise RuntimeError(f"HTTP {e.code} for {path}: {err_body}") from e
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", None)
        reason_text = str(reason) if reason is not None else str(e)
        if "CERTIFICATE_VERIFY_FAILED" in reason_text or "certificate verify failed" in reason_text:
            log("[net] SSL verification failed (URLError); retrying without verification (dev fallback)...")
            insecure_ctx = ssl._create_unverified_context()
            log(f"[http] POST {url} (insecure)")
            try:
                with urllib.request.urlopen(req, timeout=timeout, context=insecure_ctx) as resp:
                    payload = resp.read()
                    if not payload:
                        log(f"[http] <- {path} 204/empty (insecure)")
                        return {}
                    text = payload.decode("utf-8")
                    try:
                        data = json.loads(text)
                    except Exception:
                        data = {"_raw": text[:800]}
                    preview = text[:800].replace("\n", " ")
                    log(f"[http] <- {path} OK {len(payload)}b (insecure): {preview}")
                    return data
            except urllib.error.HTTPError as e2:
                err_body = e2.read().decode("utf-8", errors="replace") if hasattr(e2, "read") else ""
                raise RuntimeError(f"HTTP {e2.code} for {path}: {err_body}") from e2
        raise RuntimeError(f"Network error for {path}: {e}") from e
