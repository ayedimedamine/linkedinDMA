import logging
import asyncio
import json
from typing import List, Dict, Any
from app.core.events import EventConsumer, EventPublisher, EventType, BaseEvent, publisher as global_publisher
from app.clients.redis import redis_client
from app.services.state_store import state_store
from datetime import datetime

logger = logging.getLogger("app.services.controller")

class CollectionManager(EventConsumer):
    def __init__(self):
        super().__init__(group_name="controller_group", consumer_name="controller_0")
        self.domains = [
            "bio", "skills", "certifications", "educations", 
            "occupations", "media", "email_addresses", "phone_numbers"
        ]

    async def start(self):
        """Start the Controller loop"""
        await self.create_group("linkedin_events")
        
        logger.info("CollectionManager started. Listening for events...")
        while True:
            # Consume batch
            events = await self.consume(["linkedin_events"], count=20)
            
            for stream, messages in events:
                for message_id, message_data in messages:
                    # Parallel handling 
                    asyncio.create_task(self.process_message(stream, message_id, message_data))

    async def process_message(self, stream: str, message_id: str, message_data: Dict):
        try:
            data_str = message_data.get("data")
            if data_str:
                event_dict = json.loads(data_str)
                event = BaseEvent(**event_dict)
                await self.handle_event(event)
            
            await self.ack(stream, message_id)
        except Exception as e:
            logger.exception(f"Error processing message {message_id}")
            await self.ack(stream, message_id)

    async def handle_event(self, event: BaseEvent):
        logger.debug(f"Controller received {event.event_type} for {event.trace_id}")
        
        # Log to Global Timeline
        try:
            await state_store.add_event(event.trace_id, {
                "timestamp": datetime.utcnow().isoformat(),
                "event_type": event.event_type,
                "user_id": event.user_id,
                "payload_summary": str(event.payload)[:200] if event.payload else None
            })
        except Exception:
            logger.error(f"Failed to log event {event.event_type} to timeline", exc_info=True)
        
        if event.event_type == EventType.COLLECTION_REQUESTED:
            await self.handle_collection_requested(event)
            
        elif event.event_type == EventType.DOMAIN_FETCHED:
            await self.handle_domain_fetched(event)
            
        elif event.event_type == EventType.DOMAIN_TRANSFORMED:
            await self.handle_domain_transformed(event)
            
        if event.event_type == EventType.DOMAIN_TRANSFORM_FAILED:
            await self.handle_domain_transform_failed(event)
        
        elif event.event_type == EventType.MERGE_COMPLETED:
            await self.handle_merge_completed(event)
            
        elif event.event_type == EventType.MERGE_FAILED:
             # Even if merge fails, we might want to archive partial state or just finish
             logger.error(f"Merge failed for {event.trace_id}. Completing task anyway.")
             await self.complete_collection(event.trace_id, event.user_id)

    async def handle_collection_requested(self, event: BaseEvent):
        """
        Step 1: Initialize Task and Fan-Out to Domain Fetchers
        """
        logger.info(f"Starting collection for user {event.user_id} trace {event.trace_id}")
        
        # 1. Register Active Task in Redis (The "Brain" State)
        task_key = f"active_tasks:{event.trace_id}"
        await redis_client.client.hset(task_key, mapping={
            "user_id": event.user_id,
            "status": "fetching",
            "total_domains": str(len(self.domains)),
            "fetched_domains": "0",
            "transformed_domains": "0",
            "start_time": datetime.utcnow().isoformat(),
            "last_updated": datetime.utcnow().isoformat()
        })
        await redis_client.client.expire(task_key, 86400)
        
        # 2. Persist Initial State
        await self.emit_state_update(
            trace_id=event.trace_id, 
            user_id=event.user_id, 
            step_name="init", 
            status="completed", 
            input_data=event.payload
        )
        
        # 3. Parallel Fan-Out
        async def trigger_domain(domain):
            fetch_event = BaseEvent(
                trace_id=event.trace_id,
                user_id=event.user_id,
                event_type=EventType.DOMAIN_FETCH_REQUESTED,
                payload={"domain": domain, "access_token": event.payload.get("access_token")}
            )
            # Publish to specific stream for Worker
            stream_name = f"stream:fetch:{domain}"
            await global_publisher.publish(fetch_event, stream=stream_name)
            
            # ALSO Publish to global stream for Dashboard visualization
            await global_publisher.publish(fetch_event, stream="linkedin_events")
            
            # Log state via Event
            await self.emit_state_update(
                trace_id=event.trace_id,
                user_id=event.user_id,
                step_name=f"fetch_{domain}",
                status="pending"
            )

        # Run all domain triggers concurrently
        await asyncio.gather(*(trigger_domain(d) for d in self.domains))

    async def handle_domain_fetched(self, event: BaseEvent):
        """
        Step 2 -> 3: Receive Fetched Data -> Trigger Transform
        """
        domain = event.payload.get("domain")
        logger.info(f"Domain {domain} fetched for {event.trace_id}")
        
        # Update Redis State
        task_key = f"active_tasks:{event.trace_id}"
        await redis_client.client.hincrby(task_key, "fetched_domains", 1)
        
        # Trigger Transform
        transform_event = BaseEvent(
            trace_id=event.trace_id,
            user_id=event.user_id,
            event_type=EventType.DOMAIN_TRANSFORM_REQUESTED,
            payload=event.payload # Pass raw data
        )
        stream_name = f"stream:transform:{domain}"
        await global_publisher.publish(transform_event, stream=stream_name)
        
        await self.emit_state_update(
            trace_id=event.trace_id,
            user_id=event.user_id,
            step_name=f"transform_{domain}",
            status="pending"
        )
        
        # Check if ALL domains have been fetched
        total = int(await redis_client.client.hget(task_key, "total_domains") or 0)
        current_fetched = int(await redis_client.client.hget(task_key, "fetched_domains") or 0)
        
        if current_fetched >= total:
            logger.info(f"All domains fetched for {event.trace_id}. Emitting fetch.completed")
            fc_event = BaseEvent(
                trace_id=event.trace_id,
                user_id=event.user_id,
                event_type=EventType.FETCH_COMPLETED,
                payload={"status": "success"}
            )
            await global_publisher.publish(fc_event, stream="linkedin_events")

    async def handle_domain_transformed(self, event: BaseEvent):
        """
        Step 4 -> 5: Receive Transformed Data -> Check Completeness -> Trigger Merge
        """
        domain = event.payload.get("domain")
        logger.info(f"Domain {domain} transformed for {event.trace_id}")
        
        task_key = f"active_tasks:{event.trace_id}"
        new_count = await redis_client.client.hincrby(task_key, "transformed_domains", 1)
        
        # Check if all domains are done
        total = int(await redis_client.client.hget(task_key, "total_domains") or 0)
        
        if new_count >= total:
            await self.trigger_merge(event.trace_id, event.user_id)

    async def handle_domain_transform_failed(self, event: BaseEvent):
        """
        Handle failed transform to ensure task completion via Merge (best effort).
        """
        domain = event.payload.get("domain")
        logger.warning(f"Domain {domain} transform failed for {event.trace_id}")
        
        task_key = f"active_tasks:{event.trace_id}"
        # Increment processed (even if failed)
        new_count = await redis_client.client.hincrby(task_key, "transformed_domains", 1)
        
        total = int(await redis_client.client.hget(task_key, "total_domains") or 0)
        
        if new_count >= total:
            await self.trigger_merge(event.trace_id, event.user_id)

    async def trigger_merge(self, trace_id: str, user_id: str):
        """Step 5: Trigger Data Merger"""
        logger.info(f"All domains transformed for {trace_id}. Triggering Merge.")
        
        merge_event = BaseEvent(
            trace_id=trace_id,
            user_id=user_id,
            event_type=EventType.MERGE_REQUESTED,
            payload={}
        )
        # Direct stream for worker 
        await global_publisher.publish(merge_event, stream="stream:merge")
        # Global stream for dashboard
        await global_publisher.publish(merge_event, stream="linkedin_events")

    async def handle_merge_completed(self, event: BaseEvent):
        """Step 6: Merge Done -> Trigger Archive -> Complete"""
        logger.info(f"Merge completed for {event.trace_id}. Triggering Archive.")
        
        # Trigger Archive
        archive_event = BaseEvent(
            trace_id=event.trace_id,
            user_id=event.user_id,
            event_type=EventType.ARCHIVE_REQUESTED,
            payload=event.payload # Pass merged data just in case, though Archiver fetches state
        )
        await global_publisher.publish(archive_event, stream="linkedin_events")
        
        # We can mark the overall task as completed now, or wait for archive?
        # Let's Mark completed now so the user sees "Success" quickly. Archiving is background.
        await self.complete_collection(event.trace_id, event.user_id)

    async def complete_collection(self, trace_id: str, user_id: str):
        logger.info(f"Task Workflow Completed for {trace_id}.")
        
        # Emit Success Event
        completion_event = BaseEvent(
            trace_id=trace_id,
            user_id=user_id,
            event_type=EventType.TASK_COMPLETED,
            payload={"status": "success"}
        )
        await global_publisher.publish(completion_event, stream="linkedin_events")
        
        # Update State
        await redis_client.client.hset(f"active_tasks:{trace_id}", "status", "completed")
        await self.emit_state_update(
            trace_id=trace_id,
            user_id=user_id,
            step_name="completion",
            status="completed"
        )
            
    async def emit_state_update(self, trace_id, user_id, step_name, status, input_data=None, output_data=None, error=None):
        event = BaseEvent(
            trace_id=trace_id,
            user_id=user_id,
            event_type=EventType.STATE_UPDATE_REQUESTED,
            payload={
                "step_name": step_name,
                "status": status,
                "input_data": input_data,
                "output_data": output_data,
                "error": error
            }
        )
        await global_publisher.publish(event, stream="stream:state")

collection_manager = CollectionManager()
