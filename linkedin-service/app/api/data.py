from fastapi import APIRouter, Query, Response, status
from typing import Dict, Any
import uuid
import logging
from datetime import datetime

from app.core.events import BaseEvent, EventType, publisher as global_publisher

logger = logging.getLogger("app.api.data")

router = APIRouter()

@router.post("/collect", status_code=status.HTTP_202_ACCEPTED)
async def collect_all_domains(
    user_id: str,
    access_token: str = Query(..., description="LinkedIn access token"),
):
    """
    Initiate asynchronous data collection for all domains.
    Returns a trace_id to track progress via the Dashboard API.
    """
    trace_id = str(uuid.uuid4())
    logger.info(f"Received collection request for user {user_id} trace {trace_id}")
    
    event = BaseEvent(
        trace_id=trace_id,
        user_id=user_id,
        event_type=EventType.COLLECTION_REQUESTED,
        payload={
            "access_token": access_token # PII warning: in prod, encrypt or handle securely
        }
    )
    
    # Publish to main stream (Controller listens to this)
    await global_publisher.publish(event, stream="linkedin_events")
    
    return {
        "status": "accepted",
        "message": "Collection started in background",
        "trace_id": trace_id,
        "user_id": user_id,
        "timestamp": datetime.utcnow().isoformat(),
        "status_url": f"/dashboard/tasks/{trace_id}"
    }
