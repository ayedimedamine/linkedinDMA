import redis.asyncio as redis
from app.core.config import get_settings
import logging

logger = logging.getLogger("app.clients.redis")

class RedisClient:
    client: redis.Redis = None
    
    async def connect(self):
        settings = get_settings()
        self.client = redis.from_url(settings.REDIS_URL, decode_responses=True)
        try:
            await self.client.ping()
            logger.info("Connected to Redis")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    async def close(self):
        if self.client:
            await self.client.close()
            logger.info("Closed Redis connection")

    def get_client(self):
        return self.client

    async def schedule_event(self, stream: str, event_data: str, delay: int):
        """
        Add an event to the delayed queue (ZSET).
        score = now + delay
        member = JSON string containing {stream, event_data}
        """
        import time
        import json
        
        if not self.client: return
        
        execute_at = time.time() + delay
        payload = json.dumps({
            "stream": stream,
            "data": event_data # The original XADD "data" field (JSON event)
        })
        
        await self.client.zadd("mq:delayed", {payload: execute_at})
        logger.info(f"Scheduled event retry in {delay}s for {stream}")

    async def get_and_remove_ready_events(self):
        """
        Atomically fetch and remove events that are ready to be processed.
        Returns list of {stream, data} dicts.
        """
        import time
        import json
        
        if not self.client: return []
        
        now = time.time()
        
        # WATCH/MULTI approach or Lua script is best for atomicity, 
        # but for this MVP, we can do ZRANGE then ZREM. 
        # Any race condition just means double processing which is idempotent-ish or acceptable.
        # Ideally: Lua script.
        
        script = """
        local ready = redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1])
        if #ready > 0 then
            redis.call('ZREM', KEYS[1], unpack(ready))
        end
        return ready
        """
        
        try:
            ready_json_list = await self.client.eval(script, 1, "mq:delayed", now)
            return [json.loads(x) for x in ready_json_list]
        except Exception as e:
            logger.error(f"Error processing delayed queue: {e}")
            return []

redis_client = RedisClient()
