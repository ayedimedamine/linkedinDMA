from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
import logging
from app.clients.redis import redis_client

router = APIRouter()
logger = logging.getLogger("app.api.dashboard")

class RetryRequest(BaseModel):
    step: str

from app.core.events import BaseEvent, EventType, publisher as global_publisher

@router.post("/tasks/{trace_id}/retry")
async def retry_task(trace_id: str, request: RetryRequest):
    """
    Trigger a retry for a specific step in a trace.
    This effectively re-publishes the event that corresponds to that step.
    """
    logger.info(f"Retry requested for trace={trace_id} step={request.step}")
    
    try:
        # Determine event type and payload based on step
        # step format: fetch_bio, transform_skills, etc.
        parts = request.step.split("_")
        stage = parts[0] # fetch or transform
        domain = "_".join(parts[1:])
        
        event_type = None
        payload = {"domain": domain}
        
        # We need to construct a valid BaseEvent
        # Ideally we fetch the original input from StateStore, but for MVP we approximate
        
        if stage == "fetch":
            event_type = EventType.DOMAIN_FETCH_REQUESTED
            
            # Robust input retrieval:
            # 1. Try step input (might just be domain)
            # 2. Try 'init' step input (should have access_token)
            
            from app.services.state_store import state_store
            state = await state_store.get_state(trace_id)
            
            # Default payload
            payload = {"domain": domain, "retry_count": 0} # Reset retry count on manual
            
            if state and "steps" in state:
                # 1. Get Domain from current step if available
                current_step = state["steps"].get(request.step)
                if current_step and "input" in current_step:
                    payload.update(current_step["input"])
                
                # 2. MUST get access_token from 'init'
                init_step = state["steps"].get("init")
                if init_step and "input" in init_step:
                    token = init_step["input"].get("access_token")
                    user_id_from_init = init_step["input"].get("user_id") # explicit extraction
                    if token:
                        payload["access_token"] = token
            
            if "access_token" not in payload:
                 logger.warning(f"Retry {request.step}: Could not find access_token in state")
                 # We might proceed and hope the worker handles it? Or fail fast?
                 # Failsafe: check if we can get it from the user history? 
                 # For now, let's proceed, maybe it was in the step input.

        elif stage == "transform":
            event_type = EventType.DOMAIN_TRANSFORM_REQUESTED
            from app.services.state_store import state_store
            state = await state_store.get_state(trace_id)
            if state and "steps" in state:
                 # We need the 'fetch' output as input for transform
                 fetch_step = state["steps"].get(f"fetch_{domain}")
                 if fetch_step and "output" in fetch_step:
                     payload = {"domain": domain, "data": fetch_step["output"]}
        
        if not event_type:
             raise ValueError(f"Unknown retry step type: {stage}")

        event = BaseEvent(
            trace_id=trace_id,
            user_id="unknown", # We should get this from state too
            event_type=event_type,
            payload=payload
        )
        
        # If we found user_id in state, use it
        if 'state' in locals() and state and "user_id" in state:
            event.user_id = state["user_id"]

        # Publish
        # For fetch, we publish to both the specific worker stream AND global for visibility
        if stage == "fetch":
             await global_publisher.publish(event, stream=f"stream:fetch:{domain}")
             await global_publisher.publish(event, stream="linkedin_events")
        elif stage == "transform":
             await global_publisher.publish(event, stream=f"stream:transform:{domain}")
             # Transform events usually internally triggered, but exposing to global helps debugging
             await global_publisher.publish(event, stream="linkedin_events")
        
        return {"status": "retry_initiated", "trace_id": trace_id}

    except Exception as e:
        logger.error(f"Failed to retry task: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/history")
async def get_user_history(user_id: str, limit: int = 20):
    """
    Fetch recent activity/history for a specific user.
    """
    from app.services.state_store import state_store
    
    try:
        activity = await state_store.get_user_activity(user_id, limit=limit)
        # Convert _id to string for JSON serialization
        for item in activity:
            if "_id" in item:
                item["_id"] = str(item["_id"])
        return {"history": activity}
    except Exception as e:
        logger.error(f"Failed to fetch history: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/stats")
async def get_stats():
    return {"status": "ok"}
