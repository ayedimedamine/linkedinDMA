from typing import List, Dict, Any
from .models import MongoMediaDoc


def map_snapshot_to_mongo(items: List[dict]) -> Dict[str, Any]:
    """Split media into general links and profile image."""
    media_links: List[dict] = []
    profile_imgs: List[dict] = []

    for item in items:
        model = MongoMediaDoc.model_validate(item)
        data = model.model_dump(by_alias=True)
        link = data.get("Media Link") or data.get("media_link")
        desc_val = data.get("Media Description") or data.get("media_description") or ""
        date_val = data.get("Date/Time") or data.get("date_time") or ""

        lower_link = link.lower() if link else ""
        lower_date = date_val.lower()

        # Heuristic: treat as profile media if link or date metadata mentions "profile"
        if ("profile" in lower_link) or ("profile" in lower_date):
            profile_imgs.append(
                {
                    "profile_img Link": link,
                    "Media Description": desc_val,
                }
            )
        else:
            media_links.append(
                {
                    "Media Link": link,
                    "Media Description": desc_val,
                }
            )

    return {
        "uploaded_media_links": media_links,
        "profile_imgs_links": profile_imgs,
    }
