"""Base Pydantic models shared by all modules."""

from typing import Any

from pydantic import BaseModel, ConfigDict


class APIModel(BaseModel):
    """Base for response schemas; can be built from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class APIInput(BaseModel):
    """Base for request bodies: unknown fields are rejected and strings are trimmed."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any = None
    request_id: str | None = None


class ErrorResponse(BaseModel):
    """Documented shape of every error response."""

    error: ErrorBody
