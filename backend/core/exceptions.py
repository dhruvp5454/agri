"""Consistent JSON error responses and the ServiceUnavailable state."""
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import status
from rest_framework.exceptions import APIException, NotAuthenticated
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ServiceUnavailableError(APIException):
    """Raised when an optional integration (API key, trained model) is not configured.

    The frontend renders an honest, feature-specific 'unavailable' state.
    """

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "This feature requires an external integration that is not configured."
    default_code = "service_unavailable"


def api_exception_handler(exc, context):
    # A JWT can outlive the account it was issued for. SimpleJWT lets that lookup
    # raise DoesNotExist, which is not an APIException, so without this it escapes
    # as an unhandled HTTP 500 instead of telling the client to sign in again.
    if isinstance(exc, ObjectDoesNotExist):
        exc = NotAuthenticated(
            "Your login token refers to an account that no longer exists. Please sign in again."
        )
    response = exception_handler(exc, context)
    if response is None:
        return None
    detail = response.data
    if isinstance(detail, dict) and "detail" in detail:
        message = str(detail["detail"])
        code = getattr(detail.get("code", None), "value", "error")
        errors = detail.get("errors") or {}
    else:
        message = "Invalid input."
        code = "validation_error"
        errors = detail if isinstance(detail, dict) else {"non_field_errors": detail}
    response.data = {
        "success": False,
        "error": {"code": code, "message": message, "errors": errors},
    }
    return response


def api_error_response(code, message, errors=None, status_code=status.HTTP_400_BAD_REQUEST):
    return Response(
        {"success": False, "error": {"code": code, "message": message, "errors": errors or {}}},
        status=status_code,
    )
