from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class AllDataResponse(BaseModel):
    """Unified response containing all domain data for a user."""
    user_id: str
    bio: Optional[Dict[str, Any]] = None
    skills: Optional[Dict[str, Any]] = None
    certifications: Optional[Dict[str, Any]] = None
    educations: Optional[Dict[str, Any]] = None
    occupations: Optional[Dict[str, Any]] = None
    media: Optional[Dict[str, Any]] = None
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
