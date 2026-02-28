import os

API_BASE = os.environ.get("IIKO_API_BASE", "https://api-ru.iiko.services").strip()
API_LOGIN = os.environ.get("IIKO_API_LOGIN", "").strip()
