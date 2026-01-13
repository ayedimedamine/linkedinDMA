from pydantic import BaseModel, Field
from typing import  Optional




class MongoSkillDoc(BaseModel):
    """Normalized skill document for Mongo storage."""

    name: Optional[str] = Field(default=None, alias="Name")

    model_config = {
        "populate_by_name": True,
        "validate_by_name": True,
    }
