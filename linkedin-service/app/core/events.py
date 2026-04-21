from enum import StrEnum
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from datetime import datetime
import uuid
import json
import logging
from app.clients.redis import redis_client

logger = logging.getLogger("app.core.events")

class EventType(StrEnum):
    # Collection Lifecycle
    COLLECTION_REQUESTED = "collection.requested"
    COLLECTION_COMPLETED = "collection.completed"
    COLLECTION_FAILED = "collection.failed"
    
    # Domain Fetching
    DOMAIN_FETCH_REQUESTED = "domain.fetch.requested"
    DOMAIN_FETCHED = "domain.fetched"
    DOMAIN_FETCH_FAILED = "domain.fetch.failed"
    FETCH_COMPLETED = "fetch.completed"
    
    # Domain Transformation
    DOMAIN_TRANSFORM_REQUESTED = "domain.transform.requested"
    DOMAIN_TRANSFORMED = "domain.transformed"
    DOMAIN_TRANSFORM_FAILED = "domain.transform.failed"
    
    # Merge
    MERGE_REQUESTED = "merge.requested"
    MERGE_COMPLETED = "merge.completed"
    MERGE_FAILED = "merge.failed"

    # Archive
    ARCHIVE_REQUESTED = "archive.requested"
    ARCHIVE_COMPLETED = "archive.completed"
    ARCHIVE_FAILED = "archive.failed"

    # Task
    TASK_COMPLETED = "task.completed"
    
    # State Persistence
    STATE_UPDATE_REQUESTED = "state.update.requested"
    
    # Retry/Audit
    RETRY_SCHEDULED = "task.retry.scheduled"

class BaseEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    trace_id: str
    user_id: str
    event_type: EventType
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    payload: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        use_enum_values = True

class EventPublisher:
    def __init__(self, redis=redis_client):
        self.redis = redis

    async def publish(self, event: BaseEvent, stream: str = "linkedin_events"):
        """
        Publish an event to a specific Redis Stream.
        Topic-based streams can be used (e.g., 'stream:fetch:bio').
        """
        if not self.redis.client:
            logger.error("Redis client not initialized")
            return
            
        try:
            # We dump the whole model to JSON. 
            # Redis Streams store Key-Values. We typically store 'data': JSON.
            data = event.model_dump_json()
            await self.redis.client.xadd(stream, {"data": data})
            logger.debug(f"Published event {event.event_type} to {stream}")
        except Exception as e:
            logger.exception(f"Failed to publish event {event.event_type}")
            raise
    async def publish_dlq(self, original_stream: str, original_message_id: str, event: BaseEvent, error: str):
        """
        Publish a failed event to the Dead Letter Queue.
        """
        if not self.redis.client:
            logger.error("Redis client not initialized")
            return
            
        try:
            # Wrap original event with failure metadata
            dlq_payload = {
                "original_stream": original_stream,
                "original_message_id": original_message_id,
                "error": str(error),
                "failed_at": datetime.utcnow().isoformat(),
                "event": event.model_dump(mode='json')
            }
            
            # Store as JSON in DLQ stream
            await self.redis.client.xadd("linkedin_dlq", {"data": json.dumps(dlq_payload)})
            logger.warning(f"Moved event {event.event_type} (Trace: {event.trace_id}) to DLQ due to: {error}")
        except Exception as e:
            logger.exception("Failed to publish to DLQ")
            raise
class EventConsumer:
    def __init__(self, group_name: str, consumer_name: str, redis=redis_client):
        self.group_name = group_name
        self.consumer_name = consumer_name
        self.redis = redis
        
    async def create_group(self, stream: str):
        try:
            await self.redis.client.xgroup_create(stream, self.group_name, id="0", mkstream=True)
            logger.info(f"Created consumer group {self.group_name} on {stream}")
        except Exception as e:
            # Group likely exists
            pass

    async def consume(self, streams: List[str], count: int = 1, block: int = 5000):
        """
        Consume events from shared streams using Consumer Group.
        streams: List of stream keys to listen to.
        """
        try:
            # keys dict for xreadgroup: {stream_name: ">"} means read new messages
            streams_dict = {s: ">" for s in streams}
            
            results = await self.redis.client.xreadgroup(
                groupname=self.group_name,
                consumername=self.consumer_name,
                streams=streams_dict,
                count=count,
                block=block
            )
            return results
        except Exception as e:
            logger.exception("Error consuming events")
            return []
            
    async def ack(self, stream: str, message_id: str):
        await self.redis.client.xack(stream, self.group_name, message_id)

publisher = EventPublisher()
