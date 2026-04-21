from typing import List, Dict, Any

def map_snapshot_to_mongo(items: List[dict]) -> Dict[str, Any]:
    """Convert a flat list of snapshot items into standardized dict."""
    return {"email_addresses": items}
