from typing import Any, List, Optional


def api_response(
    *,
    status: str,
    status_code: int,
    message: str,
    data: Any = None,
    errors: Optional[List[Any]] = None,
) -> dict:
    return {
        "status": status,
        "statusCode": status_code,
        "message": message,
        "data": data,
        "errors": errors or [],
    }


def success_response(message: str, data: Any = None, status_code: int = 200) -> dict:
    return api_response(
        status="success",
        status_code=status_code,
        message=message,
        data=data,
        errors=[],
    )


def error_response(
    message: str,
    *,
    status_code: int,
    errors: Optional[List[Any]] = None,
) -> dict:
    return api_response(
        status="error",
        status_code=status_code,
        message=message,
        data=None,
        errors=errors or [message],
    )
