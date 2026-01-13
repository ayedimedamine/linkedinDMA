from typing import List, Dict, Any
from .models import MongoSkillDoc


def map_snapshot_to_mongo(items: List[dict]) -> Dict[str, Any]:
    """Convert a flat list of skill snapshot items into a names list document."""
    skills: List[str] = []
    for item in items:
        model = MongoSkillDoc.model_validate(item)
        if model.name:
            skills.append(str(model.name))
    return {"skills": skills}
