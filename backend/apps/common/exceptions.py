import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger("nexora.api")


def exception_handler(exc, context):
    """DRF's handler plus a safe JSON 500: internals are logged, never returned to the client."""
    response = drf_exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API exception in %s", context.get("view").__class__.__name__)
        return Response(
            {"detail": "An unexpected error occurred.", "code": "server_error"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
    # Expose the machine-readable error code (e.g. "email_not_verified") next to the message so
    # clients can branch on it without string-matching.
    data = response.data
    if isinstance(data, dict) and hasattr(data.get("detail"), "code"):
        data["code"] = data["detail"].code
    return response
