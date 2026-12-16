"""CSRF validation and browser security headers."""

import hmac

from fastapi import Request
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import HTMLResponse, Response

from app.auth.sessions import session_from_request

_STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; "
        "connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    ),
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
}


async def csrf_and_security_headers(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    """Reject unsafe requests without a valid cookie-bound CSRF token."""
    settings = request.app.state.settings
    response: Response
    if request.method.upper() in _STATE_CHANGING_METHODS:
        session_payload = session_from_request(request, settings)
        expected = session_payload.get("csrf_token") if session_payload else None
        supplied = request.headers.get("X-CSRF-Token")
        if not supplied:
            await request.body()
            form = await request.form()
            form_token = form.get("csrf_token")
            supplied = form_token if isinstance(form_token, str) else None
        if not expected or not supplied or not hmac.compare_digest(expected, supplied):
            response = HTMLResponse(
                "<!doctype html><html lang='en'><title>Request rejected</title>"
                "<h1>Request could not be verified</h1><p>Reload the page and try again.</p>",
                status_code=403,
            )
        else:
            response = await call_next(request)
    else:
        response = await call_next(request)

    for name, value in _SECURITY_HEADERS.items():
        response.headers[name] = value
    return response
