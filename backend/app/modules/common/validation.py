from fastapi import HTTPException, status
from pydantic import BaseModel


def reject_null_updates(payload: BaseModel, fields: set[str]) -> None:
    for field in fields:
        if field in payload.model_fields_set and getattr(payload, field) is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{field} cannot be null",
            )
