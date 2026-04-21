import logging
import json
import asyncio
from typing import Dict, Any

from app.core.events import EventConsumer, BaseEvent, EventType, publisher as global_publisher
from app.services.state_store import state_store
from app.clients.redis import redis_client

# Import Domain Mappers
# Note: In a real scenario we'd use dynamic import or a registry
from app.domains.bio.mapper import map_snapshot_to_mongo as map_bio
from app.domains.skills.mapper import map_snapshot_to_mongo as map_skills
from app.domains.certifications.mapper import map_snapshot_to_mongo as map_certifications
from app.domains.educations.mapper import map_snapshot_to_mongo as map_educations
from app.domains.occupations.mapper import map_snapshot_to_mongo as map_occupations
from app.domains.media.mapper import map_snapshot_to_mongo as map_media
from app.domains.email_addresses.mapper import map_snapshot_to_mongo as map_email_addresses
from app.domains.phone_numbers.mapper import map_snapshot_to_mongo as map_phone_numbers

logger = logging.getLogger("app.workers.transformer")

class DataTransformerWorker(EventConsumer):
    def __init__(self):
        super().__init__(group_name="transformer_group", consumer_name="transformer_0")
        self.mappers = {
            "bio": map_bio,
            "skills": map_skills,
            "certifications": map_certifications,
            "educations": map_educations,
            "occupations": map_occupations,
            "media": map_media,
            "email_addresses": map_email_addresses,
            "phone_numbers": map_phone_numbers,
        }

    async def start(self):
        """
        Listen to transformation streams: stream:transform:bio, etc.
        """
        streams = [f"stream:transform:{domain}" for domain in self.mappers.keys()]
        
        for stream in streams:
            await self.create_group(stream)
            
        logger.info(f"DataTransformerWorker started. Listening to {len(streams)} streams...")
        
        while True:
            events = await self.consume(streams, count=20)
            
            for stream, messages in events:
                for message_id, message_data in messages:
                    asyncio.create_task(self.process_message(stream, message_id, message_data))

    async def process_message(self, stream: str, message_id: str, message_data: Dict):
        try:
            data_str = message_data.get("data")
            if data_str:
                event_dict = json.loads(data_str)
                event = BaseEvent(**event_dict)
                await self.handle_transform(event, stream)
            
            await self.ack(stream, message_id)
        except Exception as e:
            logger.exception(f"Error processing transform request {message_id}")
            await self.ack(stream, message_id)

    async def handle_transform(self, event: BaseEvent, stream: str):
        domain = event.payload.get("domain")
        raw_data = event.payload.get("data")
        
        if not domain:
            logger.error("Missing domain in payload")
            return
            
        mapper = self.mappers.get(domain)
        if not mapper:
            logger.error(f"No mapper found for domain {domain}")
            return
            
        logger.info(f"Transforming {domain} for {event.trace_id}")
        
        logger.info(f"Transforming {domain} for {event.trace_id}")
        
        await self.emit_state_update(
            trace_id=event.trace_id,
            user_id=event.user_id,
            step_name=f"transform_{domain}",
            status="running"
        )
        
        try:
            # Execute Mapper
            # Mappers are synchronous usually
            if asyncio.iscoroutinefunction(mapper):
                transformed_data = await mapper(raw_data)
            else:
                transformed_data = mapper(raw_data)
            
            # Emit Result
            transformed_event = BaseEvent(
                trace_id=event.trace_id,
                user_id=event.user_id,
                event_type=EventType.DOMAIN_TRANSFORMED,
                payload={
                    "domain": domain,
                    "data": transformed_data
                }
            )
            
            # Publish to main stream (Controller listens to this)
            await global_publisher.publish(transformed_event, stream="linkedin_events")
            
            await self.emit_state_update(
                trace_id=event.trace_id,
                user_id=event.user_id,
                step_name=f"transform_{domain}",
                status="completed",
                output_data={"data": transformed_data}
            )
            
        except Exception as e:
            logger.exception(f"Transform failed for {domain}")
            
            # Emit Failure Event
            failed_event = BaseEvent(
                trace_id=event.trace_id,
                user_id=event.user_id,
                event_type=EventType.DOMAIN_TRANSFORM_FAILED,
                payload={
                    "domain": domain,
                    "error": str(e)
                }
            )
            await global_publisher.publish(failed_event, stream="linkedin_events")

            await self.emit_state_update(
                trace_id=event.trace_id,
                user_id=event.user_id,
                step_name=f"transform_{domain}",
                status="failed",
                error=str(e)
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

transformer_worker = DataTransformerWorker()
