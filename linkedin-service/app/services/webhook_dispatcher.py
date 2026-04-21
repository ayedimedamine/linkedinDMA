import logging
import json
import httpx
from app.core.events import EventConsumer, BaseEvent
from app.clients.mongodb import db
from app.clients.redis import redis_client
from datetime import datetime

logger = logging.getLogger("app.services.webhook_dispatcher")

class WebhookDispatcher(EventConsumer):
    def __init__(self):
        super().__init__(group_name="webhook_group", consumer_name="dispatcher_0")
        self.http_client = httpx.AsyncClient(timeout=10.0)

    async def start(self):
        """Start listening for events to dispatch via webhooks"""
        # Subscribe to all relevant streams (e.g., 'linkedin_events', or specific domain streams if needed)
        # For this example, we assume all public events are on "linkedin_events"
        await self.create_group("linkedin_events")
        
        logger.info("WebhookDispatcher started.")
        while True:
            events = await self.consume(["linkedin_events"])
            for stream, messages in events:
                for message_id, message_data in messages:
                    try:
                        data_str = message_data.get("data")
                        if data_str:
                            event_dict = json.loads(data_str)
                            event = BaseEvent(**event_dict)
                            await self.dispatch(event)
                            
                        await self.ack(stream, message_id)
                    except Exception as e:
                        logger.exception(f"Error dispatching webhook for message {message_id}")
                        await self.ack(stream, message_id)

    async def dispatch(self, event: BaseEvent):
        """Find subscribers and POST the event"""
        try:
            # Lookup subscriptions for this event type
            # Collection: webhook_subscriptions
            # Schema: { base_url: "...", events: ["collection.completed", ...] }
            cursor = db.get_db()["webhook_subscriptions"].find({
                "events": event.event_type
            })
            
            async for sub in cursor:
                url = sub.get("target_url")
                if not url:
                    continue
                    
                # We fire and forget (or retry in background)
                start_time = datetime.utcnow()
                status = "failed"
                status_code = 0
                error_msg = None
                
                try:
                    response = await self.http_client.post(
                        url, 
                        json=event.model_dump(mode="json"),
                        headers={"X-Event-Type": event.event_type}
                    )
                    status_code = response.status_code
                    if 200 <= status_code < 300:
                        status = "success"
                        logger.info(f"Webhook sent to {url}: {status_code}")
                    else:
                        status = "failed" # Non-2xx considered generic failure for now
                        error_msg = f"HTTP {status_code}"
                        logger.warning(f"Webhook failed to {url}: {status_code}")

                except Exception as req_err:
                    error_msg = str(req_err)
                    logger.error(f"Failed to send webhook to {url}: {req_err}")
                
                duration = (datetime.utcnow() - start_time).total_seconds()

                # Log to MongoDB & Redis
                log_entry = {
                    "event_type": "webhook.log",
                    "timestamp": datetime.utcnow().isoformat(),
                    "payload": {
                        "target_url": url,
                        "original_event": event.event_type,
                        "status": status,
                        "status_code": status_code,
                        "duration": duration,
                        "error": error_msg
                    }
                }
                
                # Persist
                try:
                    await db.get_db()["webhook_logs"].insert_one(log_entry.copy())
                except Exception as e:
                    logger.error(f"Failed to save webhook log: {e}")

                # Broadcast
                try:
                    if redis_client.client:
                        await redis_client.client.xadd("linkedin_events", {"data": json.dumps(log_entry)})
                except Exception as e:
                    logger.error(f"Failed to broadcast webhook log: {e}")
                    
        except Exception as e:
            logger.exception("Database error checking subscriptions")

webhook_dispatcher = WebhookDispatcher()
