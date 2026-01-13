from pydantic import BaseModel, Field
from typing import Optional


class OccupationIn(BaseModel):
    title: str


class OccupationOut(OccupationIn):
    id: Optional[str]


class MongoOccupationDoc(BaseModel):
    """Normalized occupation document for Mongo storage."""

    finished_on: Optional[str] = Field(default=None, alias="Finished On")
    title: Optional[str] = Field(default=None, alias="Title")
    company_name: Optional[str] = Field(default=None, alias="Company Name")
    description: Optional[str] = Field(default=None, alias="Description")
    location: Optional[str] = Field(default=None, alias="Location")
    started_on: Optional[str] = Field(default=None, alias="Started On")

    model_config = {
        "populate_by_name": True,
        "validate_by_name": True,
    }
