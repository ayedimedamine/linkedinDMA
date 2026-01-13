from typing import List, Dict, Any
from .models import MongoBioDoc

import logging
logger = logging.getLogger("app.domains.bio.mapper")
def map_snapshot_to_mongo(items: List[dict]) -> Dict[str, Any]:
    """Convert a flat list of snapshot items into MongoBioDoc dicts."""
    docs: Dict[str, Any] = {}
    for item in items:
        model = MongoBioDoc.model_validate(item)
        docs.update(model.model_dump())
    return {"bio": docs}