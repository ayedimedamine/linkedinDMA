from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime


class Task(BaseModel):
    id: str = Field(alias="_id")
    user_id: str
    domain: str
    status: str
    created_at: datetime
    updated_at: datetime
    error: Optional[str] = None

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
