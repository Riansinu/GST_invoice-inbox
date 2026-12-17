"""Streaming server-side request body limit tests."""

import anyio

from app.web.upload_limit import UploadBodySizeLimitMiddleware


def test_upload_body_limit_rejects_streamed_chunked_body():
    async def run():
        called = False
        sent = []

        async def app(scope, receive, send):
            nonlocal called
            called = True

        messages = iter([
            {"type": "http.request", "body": b"12345", "more_body": True},
            {"type": "http.request", "body": b"67890", "more_body": False},
        ])

        async def receive():
            return next(messages)

        async def send(message):
            sent.append(message)

        middleware = UploadBodySizeLimitMiddleware(app, max_bytes=5, overhead_bytes=0)
        await middleware({"type": "http", "path": "/clients/2/upload/bulk", "headers": []}, receive, send)
        assert not called
        assert sent[0]["status"] == 413

    anyio.run(run)
