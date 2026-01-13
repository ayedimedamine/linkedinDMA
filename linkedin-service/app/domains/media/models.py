from pydantic import BaseModel, Field
from typing import Optional


class MediaIn(BaseModel):
    url: str
    type: Optional[str]


class MediaOut(MediaIn):
    id: Optional[str]


class MongoMediaDoc(BaseModel):
    """Normalized media item for Mongo storage."""

    media_link: Optional[str] = Field(default=None, alias="Media Link")
    media_description: Optional[str] = Field(default=None, alias="Media Description")
    date_time: Optional[str] = Field(default=None, alias="Date/Time")

    model_config = {
        "populate_by_name": True,
        "validate_by_name": True,
    }
