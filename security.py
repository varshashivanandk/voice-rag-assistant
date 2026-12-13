# Admin token and rate limit

import hmac
import threading
import time
from collections import defaultdict, deque
from functools import wraps

from flask import jsonify, request

import config

_hits = defaultdict(deque)
_lock = threading.Lock()


def provided_token():
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return request.headers.get("X-Admin-Token", "")


def admin_protected():
    return bool(config.ADMIN_TOKEN)


def is_admin():
    if not config.ADMIN_TOKEN:
        return True
    return hmac.compare_digest(provided_token().encode(), config.ADMIN_TOKEN.encode())


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not is_admin():
            return jsonify({"error": "Admin token required"}), 401
        return view(*args, **kwargs)
    return wrapper


def rate_limited(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        limit = config.RATE_LIMIT_PER_MIN
        if limit <= 0:
            return view(*args, **kwargs)
        now = time.monotonic()
        client = request.remote_addr or "unknown"
        with _lock:
            window = _hits[client]
            while window and now - window[0] > 60:
                window.popleft()
            if len(window) >= limit:
                retry = max(1, int(60 - (now - window[0])))
                response = jsonify({"error": "Too many requests. Please wait a moment and try again."})
                response.status_code = 429
                response.headers["Retry-After"] = str(retry)
                return response
            window.append(now)
        return view(*args, **kwargs)
    return wrapper


def reset_rate_limits():
    with _lock:
        _hits.clear()
