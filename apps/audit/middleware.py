"""Middleware to store the current HTTP request in thread-local storage for audit logging."""

import threading

_thread_locals = threading.local()


def get_current_request():
    """Return the active HttpRequest for the current thread, or None."""
    return getattr(_thread_locals, "request", None)


def get_client_ip(request):
    """Extract client IP address from request headers safely."""
    if request is None:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class CurrentRequestMiddleware:
    """Attach the current request to thread-local storage for the request lifecycle."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _thread_locals.request = request
        try:
            response = self.get_response(request)
        finally:
            _thread_locals.request = None
        return response
