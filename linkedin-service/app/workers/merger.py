import logging
import json
import asyncio
from typing import Dict, Any

from app.core.events import EventConsumer, BaseEvent, EventType, publisher as global_publisher
from app.services.state_store import state_store

logger = logging.getLogger("app.workers.merger")

class DataMergerWorker(EventConsumer):
    def __init__(self):
        super().__init__(group_name="merger_group", consumer_name="merger_0")
        self.domains = [
            "bio", "skills", "certifications", "educations", 
            "occupations", "media", "email_addresses", "phone_numbers"
        ]

    async def start(self):
        """
        Listen to stream:merge
        """
        streams = ["stream:merge"]
        
        for stream in streams:
            await self.create_group(stream)
            
        logger.info("DataMergerWorker started. Listening to stream:merge...")
        
        while True:
            events = await self.consume(streams, count=5)
            
            for stream, messages in events:
                for message_id, message_data in messages:
                    asyncio.create_task(self.process_message(stream, message_id, message_data))

    async def process_message(self, stream: str, message_id: str, message_data: Dict):
        try:
            data_str = message_data.get("data")
            if data_str:
                event_dict = json.loads(data_str)
                event = BaseEvent(**event_dict)
                await self.handle_merge(event)
            
            await self.ack(stream, message_id)
        except Exception as e:
            logger.exception(f"Error processing merge request {message_id}")
            await self.ack(stream, message_id)

    async def handle_merge(self, event: BaseEvent):
        logger.info(f"Merging data for {event.trace_id}")
        
        await self.emit_state_update(
            trace_id=event.trace_id,
            user_id=event.user_id,
            step_name="merge",
            status="running"
        )
        
        try:
            # 1. Fetch Full State
            state = await state_store.get_state(event.trace_id)
            if not state or "steps" not in state:
                raise ValueError("No state found for merge")

            merged_data = {}
            missing_domains = []

            # 2. Aggregation Logic
            for domain in self.domains:
                step_key = f"transform_{domain}"
                step_data = state["steps"].get(step_key)
                
                if step_data and step_data.get("status") == "completed":
                    # Extract the actual data. 
                    # Note: We updated transformer to output {"data": ...}
                    output = step_data.get("output", {})
                    
                    # Handle both old format (direct dict) and new format (wrapped in "data") if transition handling needed
                    # prioritizing the "data" key as per recent changes
                    domain_data = output.get("data", output) 
                    
                    merged_data[domain] = domain_data
                else:
                    logger.warning(f"Merge: Missing or incomplete data for {domain} in {event.trace_id}")
                    merged_data[domain] = None 
                    missing_domains.append(domain)

            # 3. Emit Result
            completed_event = BaseEvent(
                trace_id=event.trace_id,
                user_id=event.user_id,
                event_type=EventType.MERGE_COMPLETED,
                payload={
                    "merged_data": merged_data,
                    "missing_domains": missing_domains
                }
            )
            
            await global_publisher.publish(completed_event, stream="linkedin_events")
            
            await self.emit_state_update(
                trace_id=event.trace_id,
                user_id=event.user_id,
                step_name="merge",
                status="completed",
                output_data={"data": merged_data} # Consistent with other steps
            )
            
            logger.info(f"Merge completed for {event.trace_id}")

        except Exception as e:
            logger.exception(f"Merge failed for {event.trace_id}")
            
            await self.emit_state_update(
                trace_id=event.trace_id,
                user_id=event.user_id,
                step_name="merge",
                status="failed",
                error=str(e)
            )
            
            # Emit Fail Event
            fail_event = BaseEvent(
                trace_id=event.trace_id,
                user_id=event.user_id,
                event_type=EventType.MERGE_FAILED,
                payload={"error": str(e)}
            )
            await global_publisher.publish(fail_event, stream="linkedin_events")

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

merger_worker = DataMergerWorker()
