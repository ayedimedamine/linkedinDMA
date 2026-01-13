from typing import Optional
from pydantic import BaseModel, Field
from ..base.models import BaseSnapshotResponse


class SnapshotDataItem(BaseModel):
    Websites: Optional[str] = None
    Address: Optional[str] = None
    Maiden_Name: Optional[str] = None
    Instant_Messengers: Optional[str] = None
    First_Name: Optional[str] = None
    Geo_Location: Optional[str] = None
    Twitter_Handles: Optional[str] = None
    Industry: Optional[str] = None
    Zip_Code: Optional[str] = None
    Headline: Optional[str] = None
    Summary: Optional[str] = None
    Birth_Date: Optional[str] = None
    Last_Name: Optional[str] = None


class BioResponse(BaseSnapshotResponse[SnapshotDataItem]):
    """Snapshot response specialized for Bio domain using generic base models."""


class MongoBioDoc(BaseModel):
    """Normalized bio document for Mongo storage (snake_case fields)."""

    websites: Optional[str] = Field(default=None, alias="Websites")
    address: Optional[str] = Field(default=None, alias="Address")
    maiden_name: Optional[str] = Field(default=None, alias="Maiden_Name")
    instant_messengers: Optional[str] = Field(default=None, alias="Instant_Messengers")
    first_name: Optional[str] = Field(default=None, alias="First_Name")
    geo_location: Optional[str] = Field(default=None, alias="Geo_Location")
    twitter_handles: Optional[str] = Field(default=None, alias="Twitter_Handles")
    industry: Optional[str] = Field(default=None, alias="Industry")
    zip_code: Optional[str] = Field(default=None, alias="Zip_Code")
    headline: Optional[str] = Field(default=None, alias="Headline")
    summary: Optional[str] = Field(default=None, alias="Summary")
    birth_date: Optional[str] = Field(default=None, alias="Birth_Date")
    last_name: Optional[str] = Field(default=None, alias="Last_Name")

    model_config = {
        "populate_by_name": True,
        "validate_by_name": True,
    }
