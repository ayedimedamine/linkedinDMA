from pydantic import BaseModel, Field
from typing import Optional


class CertificationIn(BaseModel):
    name: str


class CertificationOut(CertificationIn):
    id: Optional[str]


class MongoCertificationDoc(BaseModel):
    """Normalized certification document for Mongo storage."""

    name: Optional[str] = Field(default=None, alias="Name")
    authority: Optional[str] = Field(default=None, alias="Authority")
    license_number: Optional[str] = Field(default=None, alias="License Number")
    url: Optional[str] = Field(default=None, alias="Url")
    started_on: Optional[str] = Field(default=None, alias="Started On")
    finished_on: Optional[str] = Field(default=None, alias="Finished On")

    model_config = {
        "populate_by_name": True,
        "validate_by_name": True,
    }
