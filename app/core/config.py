"""환경 변수 설정. 기준: docs/02-기술-명세서.md 5절.

값은 환경 변수에서만 읽는다. 키가 없어도 앱은 뜬다.
"""

import os
import secrets
from dataclasses import dataclass
from functools import lru_cache

from core.isolation import in_demo_scope

LLM_MODES = ("auto", "model", "mock")


OPENAI_DEFAULT_BASE_URL = "https://api.openai.com/v1"  # OPENAI_BASE_URL 이 비었을 때(SDK 기본값과 같다)


def openai_client_options(settings: "Settings") -> dict:
    """OpenAI 클라이언트의 주소와 머리말. 채팅과 임베딩 클라이언트가 같이 쓴다. 값을 로그에 남기지 않는다."""
    options: dict = {"base_url": settings.openai_base_url or OPENAI_DEFAULT_BASE_URL}  # 빈 값이면 SDK 가 "" 를 쓴다
    if settings.openai_key_header and settings.openai_api_key:
        options["default_headers"] = {settings.openai_key_header: settings.openai_api_key}
    return options


def _str(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def _int(name: str, default: int) -> int:
    value = _str(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _bool(name: str, default: bool) -> bool:
    value = _str(name)
    if value is None:
        return default
    return value.lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    openai_api_key: str | None
    openai_model: str | None
    openai_embedding_model: str | None
    openai_base_url: str | None  # OpenAI 호환 게이트웨이 주소. 비면 SDK 기본 주소
    openai_key_header: str | None  # 키를 이 이름의 머리말로도 보낸다(예: x-api-key). 머리말 이름일 뿐 키가 아니다
    embedding_dim: int
    llm_mode: str
    llm_timeout_seconds: int
    llm_max_concurrency: int
    jwt_secret: str
    seed_user_password: str | None
    seed_admin_password: str | None
    demo_login_enabled: bool
    demo_public_enabled: bool
    google_client_id: str | None
    signup_enabled: bool
    schema_version: str
    seed_on_start: bool
    seed_demo_panel: bool  # 시연용 설문 패널(가짜 사용자)을 넣을지. 기본은 끔
    app_env: str
    own_brand: str
    openai_vision_model: str | None = None  # 사진 읽기(read_product_photo)만 쓸 모델 이름. 비면 OPENAI_MODEL
    demo_ai_daily_calls: int = 0
    demo_ai_daily_tokens: int = 0

    @property
    def demo_db_schema(self) -> str:
        return f"ttdemo_{self.schema_version}"

    @property
    def db_schema(self) -> str:
        return self.demo_db_schema if in_demo_scope() else f"tt_{self.schema_version}"

    @property
    def is_dev(self) -> bool:
        return self.app_env == "dev"

    def __repr__(self) -> str:  # 비밀 값이 로그에 찍히지 않게 한다
        return (
            f"Settings(app_env={self.app_env!r}, llm_mode={self.llm_mode!r}, "
            f"schema_version={self.schema_version!r})"
        )

    @classmethod
    def from_env(cls) -> "Settings":
        llm_mode = (_str("LLM_MODE", "auto") or "auto").lower()
        if llm_mode not in LLM_MODES:
            llm_mode = "auto"
        return cls(
            database_url=_str("DATABASE_URL"),
            openai_api_key=_str("OPENAI_API_KEY"),
            openai_model=_str("OPENAI_MODEL"),
            openai_embedding_model=_str("OPENAI_EMBEDDING_MODEL"),
            openai_base_url=_str("OPENAI_BASE_URL"),
            openai_key_header=_str("OPENAI_KEY_HEADER"),
            embedding_dim=_int("EMBEDDING_DIM", 1536),
            llm_mode=llm_mode,
            llm_timeout_seconds=_int("LLM_TIMEOUT_SECONDS", 30),
            llm_max_concurrency=_int("LLM_MAX_CONCURRENCY", 4),
            # 없으면 시작할 때 임의로 만든다. 재시작하면 다시 로그인해야 한다
            jwt_secret=_str("JWT_SECRET") or secrets.token_urlsafe(48),
            seed_user_password=_str("SEED_USER_PASSWORD"),
            seed_admin_password=_str("SEED_ADMIN_PASSWORD"),
            demo_login_enabled=_bool("DEMO_LOGIN_ENABLED", True),
            demo_public_enabled=_bool("DEMO_PUBLIC_ENABLED", True),
            demo_ai_daily_calls=max(0, _int("DEMO_AI_DAILY_CALLS", 0)),
            demo_ai_daily_tokens=max(0, _int("DEMO_AI_DAILY_TOKENS", 0)),
            # 구글 로그인용 클라이언트 ID. 공개 값이다. 없으면 구글 로그인 버튼과 API를 끈다
            google_client_id=_str("GOOGLE_CLIENT_ID"),
            signup_enabled=_bool("SIGNUP_ENABLED", True),
            schema_version=_str("SCHEMA_VERSION", "v3") or "v3",
            seed_on_start=_bool("SEED_ON_START", True),
            seed_demo_panel=_bool("SEED_DEMO_PANEL", False),
            app_env=(_str("APP_ENV", "prod") or "prod").lower(),
            # 관리자가 맡은 입점 브랜드. products.brand 가 이 값과 같은 상품이 우리 브랜드 상품이다(docs/02 5절)
            own_brand=_str("OWN_BRAND", "가상 브랜드 가") or "가상 브랜드 가",
            openai_vision_model=_str("OPENAI_VISION_MODEL"),
        )


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()
