"""로그인과 가입 시도 제한. 기준: docs/02-기술-명세서.md 6절.

같은 IP에서 1분에 10번을 넘으면 429 RATE_LIMITED. 횟수는 둘로 나눠 센다.
- 가입: 시도마다 센다.
- 로그인(소비자, 관리자, 구글): 실패한 시도만 센다. 프록시 뒤에서는 모든 사용자의 IP가 같게 보일 수 있어서,
  성공한 로그인까지 세면 정상 사용자가 429를 받는다.
Pod가 하나라서(replicas: 1) 메모리에 둔다. 앱마다 따로 두어 테스트끼리 섞이지 않는다.
"""

import time
from collections import deque
from collections.abc import Callable, Iterator
from threading import Lock

from fastapi import Request

from core.errors import ApiError

AUTH_LIMIT = 10
AUTH_WINDOW_SECONDS = 60.0
_SWEEP_EVERY = 500  # 이만큼 부를 때마다 오래된 IP를 지운다


class SlidingWindowLimiter:
    """키마다 최근 window 초 안의 시도 시각을 들고 있다가 limit 번을 넘으면 막는다."""

    def __init__(self, limit: int, window_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.window = window_seconds
        self.clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._calls = 0
        self._lock = Lock()

    def hit(self, key: str) -> bool:
        """시도를 하나 센다. 막아야 하면 False(막힌 시도는 세지 않는다)."""
        with self._lock:
            now, hits = self._recent(key)
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            return True

    def blocked(self, key: str) -> bool:
        """세지 않고 막혔는지만 본다."""
        with self._lock:
            return len(self._recent(key)[1]) >= self.limit

    def record(self, key: str) -> None:
        """막혔는지 보지 않고 하나 센다(실패한 로그인)."""
        with self._lock:
            now, hits = self._recent(key)
            hits.append(now)

    def _recent(self, key: str) -> tuple[float, deque[float]]:
        """지금 시각과 window 안에 남은 시각들. 잠금 안에서 부른다."""
        now = self.clock()
        cutoff = now - self.window
        self._calls += 1
        if self._calls % _SWEEP_EVERY == 0:
            self._sweep(cutoff)
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= cutoff:
            hits.popleft()
        return now, hits

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()

    def _sweep(self, cutoff: float) -> None:
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= cutoff]:
            del self._hits[key]


_create_lock = Lock()


SIGNUP = "signup"
LOGIN = "login"


def auth_limiter(app, kind: str) -> SlidingWindowLimiter:
    """앱마다, 종류(SIGNUP, LOGIN)마다 하나. 처음 부를 때 만든다."""
    name = f"auth_limiter_{kind}"
    limiter = getattr(app.state, name, None)
    if limiter is None:
        with _create_lock:
            limiter = getattr(app.state, name, None)
            if limiter is None:
                limiter = SlidingWindowLimiter(AUTH_LIMIT, AUTH_WINDOW_SECONDS)
                setattr(app.state, name, limiter)
    return limiter


def reset_auth_limiters(app) -> None:
    for kind in (SIGNUP, LOGIN):
        auth_limiter(app, kind).reset()


def client_ip(request: Request) -> str:
    """요청한 쪽의 IP.

    배포에서는 ingress-nginx 뒤에 있어 연결 주소가 모두 같다. 그래서 X-Forwarded-For의 마지막 값을 쓴다.
    마지막 값은 가장 가까운 프록시가 적은 것이라 브라우저가 앞에 값을 끼워 넣어도 바뀌지 않는다.
    """
    forwarded = request.headers.get("X-Forwarded-For", "")
    parts = [p.strip() for p in forwarded.split(",") if p.strip()]
    if parts:
        return parts[-1]
    return request.client.host if request.client else "unknown"


def limit_signup_attempts(request: Request) -> None:
    """가입 경로의 의존성. 본문을 읽기 전에 시도마다 센다."""
    if not auth_limiter(request.app, SIGNUP).hit(client_ip(request)):
        raise ApiError(429, "RATE_LIMITED")


def limit_login_failures(request: Request) -> Iterator[None]:
    """로그인 경로(소비자, 관리자, 구글)의 의존성. 실패한 시도만 센다. 성공한 로그인은 세지 않는다.

    이미 10번 실패했으면 비밀번호가 맞아도 429. 실패는 경로가 던진 4xx ApiError(401, 403, 404, 409)다.
    """
    limiter = auth_limiter(request.app, LOGIN)
    key = client_ip(request)
    if limiter.blocked(key):
        raise ApiError(429, "RATE_LIMITED")
    try:
        yield
    except ApiError as exc:
        if 400 <= exc.status_code < 500:
            limiter.record(key)
        raise
