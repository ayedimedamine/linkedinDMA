import logging
import json
import asyncio
from typing import Dict, Any

from app.core.events import EventConsumer, BaseEvent, EventType, publisher as global_publisher
from app.services.state_store import state_store

logger = logging.getLogger("app.workers.state_updater")

class StateUpdaterWorker(EventConsumer):
    def __init__(self):
        super().__init__(group_name="state_updater_group", consumer_name="state_updater_0")

    async def start(self):
        """
        Listen to state.update.requested events.
        """
        await self.create_group("stream:state")
        logger.info("StateUpdaterWorker started. Listening to stream:state...")
        
        while True:
            # Batch consume state updates
            events = await self.consume(["stream:state"], count=50, block=2000)
            
            for stream, messages in events:
                for message_id, message_data in messages:
                    # Parallel processing of updates
                    asyncio.create_task(self.process_message(stream, message_id, message_data))

    async def process_message(self, stream: str, message_id: str, message_data: Dict):
        try:
            data_str = message_data.get("data")
            if data_str:
                event_dict = json.loads(data_str)
                event = BaseEvent(**event_dict)
                
                if event.event_type == EventType.STATE_UPDATE_REQUESTED:
                    await self.handle_state_update(event)
                
            await self.ack(stream, message_id)
        except Exception as e:
            logger.exception(f"Error processing state update {message_id}")
            # If state update fails, we might want to DLQ it or just log it (idempotent usually)
            # For strict correctness, let's DLQ
            try:
                # Need original event object if possible
                if 'event' in locals():
                    await global_publisher.publish_dlq(stream, message_id, event, str(e))
            except:
                pass
            await self.ack(stream, message_id)

    async def handle_state_update(self, event: BaseEvent):
        """
        Payload expected:
        {
            "step_name": "...",
            "status": "...",
            "input_data": {...},
            "output_data": {...},
            "error": "..."
        }
        """
        payload = event.payload
        trace_id = event.trace_id
        user_id = event.user_id
        
        step_name = payload.get("step_name")
        status = payload.get("status")
        
        if not step_name or not status:
            logger.error(f"Invalid state update payload: {payload}")
            return

        logger.debug(f"Persisting state for {trace_id}:{step_name} -> {status}")
        
        await state_store.update_step_state(
            trace_id=trace_id,
            user_id=user_id,
            step_name=step_name,
            status=status,
            input_data=payload.get("input_data"),
            output_data=payload.get("output_data"),
            error=payload.get("error")
        )

state_updater_worker = StateUpdaterWorker()
