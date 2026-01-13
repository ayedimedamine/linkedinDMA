from typing import List, Dict, Any
from .models import MongoOccupationDoc


def map_snapshot_to_mongo(items: List[dict]) -> Dict[str, Any]:
    """Convert occupation snapshot items into Mongo document."""
    occupations: List[dict] = []
    for item in items:
        model = MongoOccupationDoc.model_validate(item)
        occupations.append(model.model_dump(by_alias=True))
    return {"occupations": occupations}
