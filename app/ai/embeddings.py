"""임베딩 호출 계층. 기준: docs/06-AI-에이전트-명세서.md 7절, docs/02 5절(OPENAI_EMBEDDING_MODEL).

    vectors = embed_texts(["후기 원문", ...])   # 못 쓰면 None. 예외를 올리지 않는다

- 쓸 수 있는 때: LLM_MODE 가 mock 이 아니고, OPENAI_EMBEDDING_MODEL 이 있고, 키나 주입한 클라이언트가 있다.
- 클라이언트는 `set_embedding_client`로 바꿀 수 있다. 테스트는 가짜 벡터를 돌려주는 클라이언트를 넣는다.
  주입할 클라이언트는 openai.OpenAI 처럼 `embeddings.create(model=, input=, timeout=)`를 갖춘다.
- 차원이 EMBEDDING_DIM 과 다르면 실패로 본다(reviews.embedding 은 vector(1536)).
- 입력 글과 벡터는 기록에 남기지 않는다. 실패하면 오류 종류 이름만 한 줄 남긴다.
"""

from __future__ import annotations

import logging
import threading
from typing import Any, Protocol

import openai

from core.config import Settings, get_settings, openai_client_options
from core.isolation import in_demo_scope

logger = logging.getLogger("ai.embeddings")

MAX_BATCH = 64  # 한 번에 묶어 보내는 글 수


class EmbeddingClient(Protocol):
    embeddings: Any


_lock = threading.Lock()
_injected: EmbeddingClient | None = None
_default: EmbeddingClient | None = None


def set_embedding_client(client: EmbeddingClient | None) -> None:
    """임베딩 클라이언트를 바꾼다. None 이면 환경 변수로 만드는 기본 클라이언트로 돌아간다."""
    global _injected, _default
    with _lock:
        _injected = client
        _default = None


def _resolve(settings: Settings) -> EmbeddingClient | None:
    global _default
    if in_demo_scope() or settings.llm_mode == "mock" or not settings.openai_embedding_model:
        return None
    with _lock:
        if _injected is not None:
            return _injected
        if not settings.openai_api_key:  # 값이 비었는지만 본다
            return None
        if _default is None:
            _default = openai.OpenAI(
                api_key=settings.openai_api_key,
                **openai_client_options(settings),  # OPENAI_BASE_URL, OPENAI_KEY_HEADER
                max_retries=1,
                timeout=float(settings.llm_timeout_seconds),
            )
        return _default


def embedding_available() -> bool:
    return _resolve(get_settings()) is not None


def embed_texts(texts: list[str]) -> list[list[float]] | None:
    """글마다 벡터 하나. 쓸 수 없거나 실패하면 None."""
    settings = get_settings()
    client = _resolve(settings)
    if client is None or not texts:
        return None
    out: list[list[float]] = []
    try:
        for start in range(0, len(texts), MAX_BATCH):
            batch = [t or " " for t in texts[start:start + MAX_BATCH]]
            response = client.embeddings.create(
                model=settings.openai_embedding_model,
                input=batch,
                timeout=float(settings.llm_timeout_seconds),
            )
            data = sorted(response.data, key=lambda d: getattr(d, "index", 0))
            if len(data) != len(batch):
                raise ValueError("embedding count mismatch")
            for item in data:
                vector = [float(x) for x in item.embedding]
                if len(vector) != settings.embedding_dim:
                    raise ValueError("embedding dimension mismatch")
                out.append(vector)
    except Exception as exc:  # 어떤 실패든 낱말 점수 검색으로 내려간다
        logger.warning("embedding failed", extra={"error": type(exc).__name__})
        return None
    return out
