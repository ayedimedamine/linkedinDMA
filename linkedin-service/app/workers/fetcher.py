import logging
import json
import asyncio
from datetime import datetime
from typing import Dict, Any

from app.core.events import EventConsumer, BaseEvent, EventType, publisher as global_publisher, EventPublisher
from app.services.state_store import state_store
from app.clients.redis import redis_client
from app.core.exceptions import LinkedInRateLimitError
from app.services.retry_helper import retry_helper

# Import Domain Services
from app.domains.bio.service import BioService
from app.domains.skills.service import SkillsService
from app.domains.certifications.service import CertificationsService
from app.domains.educations.service import EducationsService
from app.domains.occupations.service import OccupationsService
from app.domains.media.service import MediaService
from app.domains.email_addresses.service import EmailAddressesService
from app.domains.phone_numbers.service import PhoneNumbersService

logger = logging.getLogger("app.workers.fetcher")

class DomainFetcherWorker(EventConsumer):
    def __init__(self):
        # We might have multiple instances of this worker
        super().__init__(group_name="fetcher_group", consumer_name="fetcher_0")
        self.services = {
            "bio": BioService(),
            "skills": SkillsService(),
            "certifications": CertificationsService(),
            "educations": EducationsService(),
            "occupations": OccupationsService(),
            "media": MediaService(),
            "email_addresses": EmailAddressesService(),
            "phone_numbers": PhoneNumbersService(),
        }

    async def start(self):
        """
        Listen to multiple streams: stream:fetch:bio, stream:fetch:skills, etc.
        """
        streams = [f"stream:fetch:{domain}" for domain in self.services.keys()]
        
        # Create groups for all streams
        for stream in streams:
            await self.create_group(stream)
            
        logger.info(f"DomainFetcherWorker started. Listening to {len(streams)} streams...")
        
        while True:
            # Consume batch of events
            events = await self.consume(streams, count=20)
            
            for stream, messages in events:
                for message_id, message_data in messages:
                    # Spawn background task for each message to ensure parallelism
                    asyncio.create_task(self.process_message(stream, message_id, message_data))

    async def process_message(self, stream: str, message_id: str, message_data: Dict):
        try:
            data_str = message_data.get("data")
            if data_str:
                event_dict = json.loads(data_str)
                event = BaseEvent(**event_dict)
                await self.handle_fetch(event, stream, message_id)
            
            # ACK after successful processing
            await self.ack(stream, message_id)
            
        except Exception as e:
            logger.exception(f"Error processing fetch request {message_id}")
            # If we failed to parse or handle, move to DLQ (if we have the event object)
            # In this simple version, we log and ACK to avoid sticking
            await self.ack(stream, message_id)

    async def handle_fetch(self, event: BaseEvent, stream: str, message_id: str):
        domain = event.payload.get("domain")
        access_token = event.payload.get("access_token")
        
        # ... logic ...
        # NOTE: logic remains mostly same, just ensuring it's running in task
        
        if not domain or not access_token:
            logger.error("Missing domain or access_token in payload")
            return
            
        service = self.services.get(domain)
        if not service:
            logger.error(f"No service found for domain {domain}")
            return
            
        logger.info(f"Fetching {domain} for {event.trace_id}")
        
        # 1. Update State -> Running
        await self.emit_state_update(
            trace_id=event.trace_id,
            user_id=event.user_id,
            step_name=f"fetch_{domain}",
            status="running",
            input_data={"domain": domain} 
        )
        
        try:
            # 2. Execute Fetch
            # if domain == "bio":
            #     raise RuntimeError("Simulated Bio Failure for Testing")
                
            result = await service.fetch(access_token=access_token)
            
            # 3. Emit Result
            fetched_event = BaseEvent(
                trace_id=event.trace_id,
                user_id=event.user_id,
                event_type=EventType.DOMAIN_FETCHED,
                payload={
                    "domain": domain,
                    "data": result 
                }
            )
            await global_publisher.publish(fetched_event, stream="linkedin_events")
            
            # 4. Update State -> Completed
            await self.emit_state_update(
                trace_id=event.trace_id,
                user_id=event.user_id,
                step_name=f"fetch_{domain}",
                status="completed",
                output_data={"data": result}
            )
            
        except Exception as e:
            # Delegate all failure handling (Retry vs DLQ) to the helper
            await retry_helper.handle_failure(
                event=event,
                stream=stream,
                message_id=message_id,
                error=e,
                step_name=f"fetch_{domain}"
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

fetcher_worker = DomainFetcherWorker()
