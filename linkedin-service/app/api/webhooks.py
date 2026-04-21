from fastapi import APIRouter, Body, HTTPException
from typing import List
from app.clients.mongodb import db
from datetime import datetime

router = APIRouter()

@router.post("/subscribe")
async def subscribe_webhook(
    target_url: str = Body(..., embed=True),
    events: List[str] = Body(..., embed=True)
):
    """Register a new webhook subscription"""
    if not target_url or not events:
        raise HTTPException(status_code=400, detail="Missing target_url or events")
        
    subscription = {
        "target_url": target_url,
        "events": events,
        "created_at": datetime.utcnow()
    }
    
    # Simple upsert by URL
    await db.get_db()["webhook_subscriptions"].update_one(
        {"target_url": target_url},
        {"$set": subscription},
        upsert=True
    )
    
    return {"status": "subscribed", "target_url": target_url, "events": events}

@router.delete("/subscribe")
async def unsubscribe_webhook(target_url: str = Body(..., embed=True)):
    """Remove a webhook subscription"""
    result = await db.get_db()["webhook_subscriptions"].delete_one({"target_url": target_url})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Subscription not found")
        
    return {"status": "unsubscribed", "target_url": target_url}

@router.get("/subscriptions")
async def list_subscriptions():
    cursor = db.get_db()["webhook_subscriptions"].find()
    subs = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        subs.append(doc)
    return {"subscriptions": subs}

@router.get("/logs")
async def get_webhook_logs(limit: int = 50):
    cursor = db.get_db()["webhook_logs"].find().sort("timestamp", -1).limit(limit)
    logs = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        logs.append(doc)
    return {"logs": logs}
