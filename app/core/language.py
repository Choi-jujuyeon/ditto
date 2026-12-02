"""Select the response language per API request, independently of the account or source text."""

from contextvars import ContextVar
from typing import Literal

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

Language = Literal["en", "ko"]
request_language: ContextVar[Language | None] = ContextVar("ditto_language", default=None)


def preferred_language(header: str) -> Language | None:
    selected = None
    best = 0.0
    for option in header.split(","):
        tag, _, parameter = option.strip().partition(";")
        language = tag.strip().split("-")[0].lower()
        if language not in ("en", "ko"):
            continue
        if parameter:
            name, _, value = parameter.strip().partition("=")
            if name.lower() != "q":
                continue
            try:
                quality = float(value)
            except ValueError:
                continue
        else:
            quality = 1.0
        if best < quality <= 1.0:
            selected, best = language, quality
    return selected


def copy_text(ko: str, en: str) -> str:
    return en if request_language.get() == "en" else ko


class LanguageMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or not scope["path"].startswith("/api/"):
            await self.app(scope, receive, send)
            return
        language = preferred_language(Headers(scope=scope).get("accept-language", ""))
        token = request_language.set(language)

        async def send_response(message: Message):
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).add_vary_header("Accept-Language")
            await send(message)

        try:
            await self.app(scope, receive, send_response)
        finally:
            request_language.reset(token)
