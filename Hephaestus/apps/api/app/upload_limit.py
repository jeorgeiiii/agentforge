"""Refuse a too-large file import BEFORE its body is read (data stores, slice 2).

FastAPI reads a multipart form in full before a route or its checks run, so the size limit must sit in front:
a declared Content-Length over the limit is answered 413 at once; a body without one is counted while it streams
and cut off at the limit.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .config import get_settings

LIMITED = re.compile(r"^/data-sources/\d+/import$")
FORM_OVERHEAD = 64 * 1024  # boundaries and the small form fields around the file


class TooLarge(Exception):
    pass


class UploadLimit:
    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http" or scope.get("method") != "POST" or not LIMITED.match(scope.get("path", "")):
            await self.app(scope, receive, send)
            return
        mb = get_settings().data_stores_max_upload_mb
        limit = mb * 1024 * 1024 + FORM_OVERHEAD
        declared = dict(scope.get("headers") or []).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > limit:
            await self._refuse(send, mb)
            return
        seen = 0

        async def counted() -> dict:
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    raise TooLarge()
            return message

        try:
            await self.app(scope, counted, send)
        except TooLarge:
            await self._refuse(send, mb)

    @staticmethod
    async def _refuse(send: Any, mb: int) -> None:
        body = json.dumps({"detail": f"Keep a file under {mb} MB; split larger ones."}).encode()
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})
