import logging
import json
from datetime import datetime
from typing import Optional

from app.core.events import BaseEvent, EventType, publisher as global_publisher
from app.clients.redis import redis_client

logger = logging.getLogger("app.services.retry_helper")

# Configuration (could be moved to core/config.py)
MAX_RETRIES = 2
RETRY_DELAYS = {
    0: 5,   # 1st retry (count=0) -> 5s delay
    1: 10   # 2nd retry (count=1) -> 10s delay
}

class RetryHelper:
    """
    Centralized logic for handling task failures, retries, and DLQ routing.
    """
    
    async def handle_failure(self, event: BaseEvent, stream: str, message_id: str, error: Exception, step_name: str):
        """
        Main entry point for workers to report a failure.
        Decides whether to retry or move to DLQ.
        """
        try:
            current_retry = event.payload.get("retry_count", 0)
            
            if current_retry < MAX_RETRIES:
                await self._schedule_retry(event, stream, current_retry, error, step_name)
            else:
                await self._move_to_dlq(event, stream, message_id, error, step_name)
                
        except Exception as e:
            logger.critical(f"Critical error in RetryHelper: {e}")
            # Failsafe: Log to DLQ anyway if possible
            
    async def _schedule_retry(self, event: BaseEvent, stream: str, current_retry: int, error: Exception, step_name: str):
        delay = RETRY_DELAYS.get(current_retry, 10)
        next_retry_count = current_retry + 1
        
        logger.warning(f"Task failed: {step_name}. Retrying in {delay}s (Attempt {next_retry_count}/{MAX_RETRIES+1}). Error: {error}")

        # 1. Update State -> Running (with retry message)
        await self._emit_state_update(
            event=event,
            step_name=step_name,
            status="running", # Keep blue
            error=f"Retrying in {delay}s... (Attempt {next_retry_count})"
        )
        
        # 1.5 Emit explicit Audit Event for Traceability
        audit_event = BaseEvent(
            trace_id=event.trace_id,
            user_id=event.user_id,
            event_type=EventType.RETRY_SCHEDULED,
            payload={
                "step": step_name,
                "retry_count": next_retry_count,
                "delay_seconds": delay,
                "error": str(error)
            }
        )
        await global_publisher.publish(audit_event, stream="linkedin_events")

        # 2. Prepare Event for Retry
        # We modify the payload to increment retry_count
        retry_payload = event.payload.copy()
        retry_payload["retry_count"] = next_retry_count
        
        retry_event = BaseEvent(
            trace_id=event.trace_id,
            user_id=event.user_id,
            event_type=event.event_type, # Preserve original type
            payload=retry_payload
        )
        
        # 3. Schedule in Redis ZSET
        event_json = retry_event.model_dump_json()
        await redis_client.schedule_event(stream, event_json, delay)

    async def _move_to_dlq(self, event: BaseEvent, stream: str, message_id: str, error: Exception, step_name: str):
        logger.error(f"Max retries reached for {step_name}. Moving to DLQ. Error: {error}")
        
        # 1. Update State -> Failed (Red/Orange)
        # Check if it was a Rate Limit error vs generic
        error_msg = str(error)
        is_rate_limit = "Rate Limit" in error_msg
        
        await self._emit_state_update(
            event=event,
            step_name=step_name,
            status="failed",
            error=f"Max Retries Exceeded. Moved to DLQ. {error_msg}"
        )
        
        # 2. Publish to DLQ Stream
        await global_publisher.publish_dlq(
            original_stream=stream,
            original_message_id=message_id,
            event=event,
            error=error_msg
        )
        
        # 3. Emit Failure Event (for Dashboard Visualization)
        # Note: Dashboard looks for specific event types like 'domain.fetch.failed'
        # We infer the failure type based on the original request
        fail_type = EventType.DOMAIN_FETCH_FAILED
        if "transform" in event.event_type:
            fail_type = EventType.DOMAIN_TRANSFORM_FAILED
            
        failed_event = BaseEvent(
            trace_id=event.trace_id,
            user_id=event.user_id,
            event_type=fail_type,
            payload={
                "domain": event.payload.get("domain", "unknown"),
                "error": error_msg,
                "code": "RATE_LIMIT_EXCEEDED" if is_rate_limit else "MAX_RETRIES_EXCEEDED"
            }
        )
        await global_publisher.publish(failed_event, stream="linkedin_events")

    async def _emit_state_update(self, event: BaseEvent, step_name: str, status: str, error: str = None):
        update_event = BaseEvent(
            trace_id=event.trace_id,
            user_id=event.user_id,
            event_type=EventType.STATE_UPDATE_REQUESTED,
            payload={
                "step_name": step_name,
                "status": status,
                "error": error
            }
        )
        await global_publisher.publish(update_event, stream="stream:state")

retry_helper = RetryHelper()
