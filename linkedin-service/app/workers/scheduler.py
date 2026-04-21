import logging
import asyncio
from app.clients.redis import redis_client

logger = logging.getLogger("app.workers.scheduler")

class SchedulerWorker:
    """
    Background worker that polls Redis ZSET for delayed tasks 
    and re-publishes them to their target streams when ready.
    """
    async def start(self):
        logger.info("SchedulerWorker started. Polling mq:delayed...")
        while True:
            try:
                # 1. Fetch ready events
                # This returns a list of dicts: [{"stream": "...", "data": "..."}]
                ready_events = await redis_client.get_and_remove_ready_events()
                
                if ready_events:
                    logger.info(f"Processing {len(ready_events)} delayed events")
                    
                    for item in ready_events:
                        stream = item.get("stream")
                        data_str = item.get("data")
                        
                        if stream and data_str:
                            # Re-publish to the original stream
                            # We use raw XADD here to avoid re-wrapping in BaseEvent which generates new ID
                            # passing 'data' exactly as it was.
                            await redis_client.client.xadd(stream, {"data": data_str})
                        else:
                            logger.error("Invalid delayed event format")
                
                # 2. Sleep briefly to avoid busy loop
                await asyncio.sleep(1.0)
                
            except Exception as e:
                logger.error(f"Scheduler loop error: {e}")
                await asyncio.sleep(5.0)

scheduler_worker = SchedulerWorker()
