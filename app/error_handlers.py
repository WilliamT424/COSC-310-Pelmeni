import logging
from contextlib import contextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.errors import ConflictError, ForbiddenError, InvalidRequestError, NotFoundError

logger = logging.getLogger(__name__)

STATUS_BY_ERROR = {NotFoundError: 404, ForbiddenError: 403, ConflictError: 409, InvalidRequestError: 422}


def _domain_error_handler(status_code: int):
    def handle(request: Request, error: Exception):
        return JSONResponse(status_code=status_code, content={"detail": str(error)})
    return handle


def _storage_error_handler(request: Request, error: OSError):
    logger.error("Storage failure on %s %s", request.method, request.url.path, exc_info=error)
    return JSONResponse(status_code=500, content={"detail": "Unable to access stored data."})


def _invalid_data_handler(request: Request, error: ValidationError):
    # Request bodies are validated by FastAPI itself, so this means a stored record is malformed
    logger.error("Invalid stored data on %s %s", request.method, request.url.path, exc_info=error)
    return JSONResponse(status_code=500, content={"detail": "Stored data is invalid."})


def register_error_handlers(app: FastAPI) -> None:
    for error_type, status_code in STATUS_BY_ERROR.items():
        app.add_exception_handler(error_type, _domain_error_handler(status_code))
    app.add_exception_handler(OSError, _storage_error_handler)
    app.add_exception_handler(ValidationError, _invalid_data_handler)


@contextmanager
def storage_failure(detail: str):
    """Report a storage failure inside the block with a message specific to the operation."""
    try:
        yield
    except OSError as error:
        logger.error(detail, exc_info=error)
        raise HTTPException(status_code=500, detail=detail) from error
