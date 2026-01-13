from typing import List, Dict, Any
from .models import MongoEducationDoc


def map_snapshot_to_mongo(items: List[dict]) -> Dict[str, Any]:
    """Convert education snapshot items into Mongo document."""
    educations: List[dict] = []
    for item in items:
        model = MongoEducationDoc.model_validate(item)
        educations.append(model.model_dump(by_alias=True))
    return {"educations": educations}
