from typing import Optional
from pydantic import BaseModel, Field
from ..base.models import BaseSnapshotResponse


class SnapshotDataItem(BaseModel):
    Updated_On: Optional[str] = None
    Confirmed: Optional[str] = None
    Email_Address: Optional[str] = None
    Primary: Optional[str] = None


class EmailAddressesResponse(BaseSnapshotResponse[SnapshotDataItem]):
    """Snapshot response specialized for EmailAddresses domain using generic base models."""


class MongoEmailAddressesDoc(BaseModel):
    """Normalized email addresses document for Mongo storage (snake_case fields)."""

    updated_on: Optional[str] = Field(default=None, alias="Updated_On")
    confirmed: Optional[str] = Field(default=None, alias="Confirmed")
    email_address: Optional[str] = Field(default=None, alias="Email_Address")
    primary: Optional[str] = Field(default=None, alias="Primary")

    model_config = {
        "populate_by_name": True,
        "validate_by_name": True,
    }