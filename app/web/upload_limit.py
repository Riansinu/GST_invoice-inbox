"""ASGI-level request-body limit for upload endpoints."""

from collections.abc import Awaitable, Callable

ASGIApp = Callable[..., Awaitable[None]]


class UploadBodySizeLimitMiddleware:
    """Cap streamed upload request bodies before multipart parsing starts."""

    def __init__(self, app: ASGIApp, *, max_bytes: int, overhead_bytes: int = 64 * 1024) -> None:
        self.app = app
        self.limit = max_bytes + overhead_bytes

    async def __call__(self, scope: dict, receive: Callable, send: Callable) -> None:
        if scope.get("type") != "http" or not self._is_upload(scope.get("path", "")):
            await self.app(scope, receive, send)
            return
        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        content_length = headers.get(b"content-length", b"")
        if content_length.isdigit() and int(content_length) > self.limit:
            await self._too_large(send)
            return
        buffered: list[dict] = []
        size = 0
        while True:
            message = await receive()
            if message["type"] != "http.request":
                if message["type"] == "http.disconnect":
                    return
                continue
            size += len(message.get("body", b""))
            if size > self.limit:
                await self._too_large(send)
                return
            buffered.append(message)
            if not message.get("more_body", False):
                break
        index = 0

        async def replay_receive() -> dict:
            nonlocal index
            if index < len(buffered):
                message = buffered[index]
                index += 1
                return message
            return await receive()

        await self.app(scope, replay_receive, send)

    @staticmethod
    def _is_upload(path: str) -> bool:
        parts = path.rstrip("/").split("/")
        return len(parts) >= 4 and parts[1] == "clients" and parts[3] == "upload"

    async def _too_large(self, send: Callable) -> None:
        body = (
            b"<!doctype html><html lang='en'><title>Upload too large</title>"
            b"<h1>Upload too large</h1><p>The upload exceeds the configured size limit.</p>"
        )
        await send({"type": "http.response.start", "status": 413, "headers": [
            (b"content-type", b"text/html; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
            (b"x-content-type-options", b"nosniff"),
            (b"x-frame-options", b"DENY"),
        ]})
        await send({"type": "http.response.body", "body": body})
