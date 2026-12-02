"""Select the data namespace at the request boundary and carry it into background work."""

from contextlib import contextmanager
from contextvars import ContextVar

from starlette.datastructures import Headers
from starlette._utils import get_route_path

_demo = ContextVar("ditto_demo", default=False)
_demo_logins = {"/api/v1/auth/demo-login", "/api/v1/admin/auth/demo-login"}


def in_demo_scope() -> bool:
    return _demo.get()


@contextmanager
def demo_scope(enabled: bool = True):
    marker = _demo.set(enabled)
    try:
        yield
    finally:
        _demo.reset(marker)


def _request_uses_demo(scope) -> bool:
    from core.security import TokenError, decode_token

    path = get_route_path(scope).rstrip("/")
    if path in _demo_logins or path == "/api/v1/demo" or path.startswith("/api/v1/demo/"):
        return True
    if not path.startswith("/api/v1/") or path.startswith(("/api/v1/auth/", "/api/v1/admin/auth/")):
        return False
    scheme, _, token = Headers(scope=scope).get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return False
    try:
        return decode_token(token.strip()).get("scope") == "demo"
    except TokenError:
        return False


class DemoIsolationMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        with demo_scope(scope["type"] == "http" and _request_uses_demo(scope)):
            await self.app(scope, receive, send)
