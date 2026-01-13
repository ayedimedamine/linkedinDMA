from typing import List, Dict, Any
from .models import MongoCertificationDoc


def map_snapshot_to_mongo(items: List[dict]) -> Dict[str, Any]:
    """Convert a flat list of certification snapshot items into Mongo document."""
    certs: List[dict] = []
    for item in items:
        model = MongoCertificationDoc.model_validate(item)
        certs.append(model.model_dump())
    return {"certifications": certs}
