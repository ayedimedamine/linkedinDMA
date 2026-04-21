import time
from bson import ObjectId
from .models import LinkedinToken, StoredToken, StoredTokenOut


class TokenRepository:
    def __init__(self, db):
        self._col = db.get_collection("oauth_tokens")

    async def save(self, user_id:str, token_data : LinkedinToken):
        """Save token document. If user_id provided, enriches with metadata and upserts for user.
        
        Args:
            token_data: Token document (access_token, scope, expires_in, etc).
            user_id: (Optional) User ID to associate token with and trigger upsert.
        
        Returns:
            Insert ID or upsert result depending on whether user_id is provided.
        """
            # Validate and enrich using Pydantic model
            # created_at is auto-generated, expires_at is computed from expires_in
        stored_token = StoredToken(user_id=user_id, **token_data.model_dump())
        
        res = await self._col.update_one(
            {"user_id": user_id},
            {"$set": stored_token.model_dump()},
            upsert=True
        )
        return res.upserted_id or res.modified_count
        
    async def upsert_for_user(self, user_id: str, token_data: dict):
        # Upsert token by user_id
        res = await self._col.update_one({"user_id": user_id}, {"$set": token_data}, upsert=True)
        return res.upserted_id or res.modified_count

    async def get(self, user_id: str):
        doc = await self._col.find_one({"user_id": user_id})
        if not doc:
            return None
        if isinstance(doc.get("_id"), ObjectId):
            doc["_id"] = str(doc["_id"])
        return StoredTokenOut.model_validate(doc)
