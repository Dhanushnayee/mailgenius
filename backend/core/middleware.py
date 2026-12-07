"""Correlation request ID middleware and context variable."""

import contextvars
import re
import uuid

_request_id_var = contextvars.ContextVar("request_id", default="-")
_SAFE_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def get_current_request_id():
    """Return the correlation request ID for the active execution context."""
    return _request_id_var.get()


class RequestIDMiddleware:
    """Attach a safe correlation X-Request-ID to every request and response."""

    header_name = "HTTP_X_REQUEST_ID"
    response_header = "X-Request-ID"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        incoming = request.META.get(self.header_name, "").strip()
        request_id = incoming if _SAFE_REQUEST_ID_RE.match(incoming) else f"req_{uuid.uuid4().hex}"
        request.request_id = request_id
        token = _request_id_var.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            _request_id_var.reset(token)
        response[self.response_header] = request_id
        return response
