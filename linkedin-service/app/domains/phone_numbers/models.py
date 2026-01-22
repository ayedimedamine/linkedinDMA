from typing import Optional
from pydantic import BaseModel, Field
from ..base.models import BaseSnapshotResponse


class SnapshotDataItem(BaseModel):
    Number: Optional[str] = None
    Extension: Optional[str] = None
    Type: Optional[str] = None


class PhoneNumbersResponse(BaseSnapshotResponse[SnapshotDataItem]):
    """Snapshot response specialized for PhoneNumbers domain using generic base models."""


class MongoPhoneNumbersDoc(BaseModel):
    """Normalized phone numbers document for Mongo storage (snake_case fields)."""

    number: Optional[str] = Field(default=None, alias="Number")
    extension: Optional[str] = Field(default=None, alias="Extension")
    type: Optional[str] = Field(default=None, alias="Type")

    model_config = {
        "populate_by_name": True,
        "validate_by_name": True,
    }