import logging
import json
import io
import asyncio
from typing import Dict, Any

from app.core.events import EventConsumer, BaseEvent, EventType
from app.services.state_store import state_store
from app.clients.minio import minio_client
from app.core.config import get_settings

logger = logging.getLogger("app.workers.archiver")

class ArchiverWorker(EventConsumer):
    def __init__(self):
        super().__init__(group_name="archiver_group", consumer_name="archiver_0")

    async def start(self):
        """
        Listen to task.completed events.
        """
        await self.create_group("linkedin_events")
        logger.info("ArchiverWorker started.")
        
        while True:
            events = await self.consume(["linkedin_events"])
            for stream, messages in events:
                for message_id, message_data in messages:
                    try:
                        data_str = message_data.get("data")
                        if data_str:
                            event_dict = json.loads(data_str)
                            event = BaseEvent(**event_dict)
                            
                            if event.event_type == EventType.ARCHIVE_REQUESTED:
                                await self.handle_archive(event)
                            
                        await self.ack(stream, message_id)
                    except Exception as e:
                        logger.exception(f"Error processing archive request {message_id}")
                        await self.ack(stream, message_id)

    async def handle_archive(self, event: BaseEvent):
        logger.info(f"Archiving task {event.trace_id}")
        
        # 1. Fetch Full State from MongoDB (or use payload if passed)
        # The user requested "full details", so getting state from DB is better than just the payload
        state = await state_store.get_state(event.trace_id)
        if not state:
            logger.error(f"No state found for {event.trace_id}")
            return
            
        settings = get_settings()
        
        # 2. Prepare JSON file
        # Using a filename ending in .json enables browser/minio preview
        file_content = json.dumps(state, default=str, indent=2).encode('utf-8')
        file_name = f"{event.user_id}/{event.trace_id}_full.json"
        
        try:
            # 3. Upload to MinIO
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                lambda: minio_client.client.put_object(
                    settings.MINIO_BUCKET_ARCHIVE,
                    file_name,
                    io.BytesIO(file_content),
                    len(file_content),
                    content_type="application/json" # Explicit content type for preview
                )
            )
            
            logger.info(f"Archived to {settings.MINIO_BUCKET_ARCHIVE}/{file_name}")
            
            # 4. Update State
            await state_store.update_step_state(
                trace_id=event.trace_id,
                user_id=event.user_id,
                step_name="archive",
                status="completed",
                output_data={"path": f"s3://{settings.MINIO_BUCKET_ARCHIVE}/{file_name}"}
            )
            
        except Exception as e:
            logger.exception(f"Archive failed for {event.trace_id}")
            await state_store.update_step_state(
                trace_id=event.trace_id,
                user_id=event.user_id,
                step_name="archive",
                status="failed",
                error=str(e)
            )

archiver_worker = ArchiverWorker()
