from pydantic import BaseModel, Field
from typing import Optional



class MongoEducationDoc(BaseModel):
    """Normalized education document for Mongo storage."""

    activities: Optional[str] = Field(default=None, alias="Activities")
    degree_name: Optional[str] = Field(default=None, alias="Degree Name")
    start_date: Optional[str] = Field(default=None, alias="Start Date")
    school_name: Optional[str] = Field(default=None, alias="School Name")
    end_date: Optional[str] = Field(default=None, alias="End Date")
    notes: Optional[str] = Field(default=None, alias="Notes")

    model_config = {
        "populate_by_name": True,
        "validate_by_name": True,
    }
