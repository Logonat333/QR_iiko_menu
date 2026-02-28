from .http import http_post, log


def get_access_token() -> str:
    log("[auth] Requesting access token...")
    from .config import API_LOGIN

    if not API_LOGIN:
        raise RuntimeError(
            "IIKO_API_LOGIN is not set. Set environment variable IIKO_API_LOGIN before start."
        )

    resp = http_post("/api/1/access_token", {"apiLogin": API_LOGIN})
    token = resp.get("token")
    if not token:
        raise RuntimeError(f"No token in response: {resp}")
    log("[auth] Access token received ✅")
    return token
