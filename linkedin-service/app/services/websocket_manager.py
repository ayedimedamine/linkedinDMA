import logging
import asyncio
import json
from typing import List
from fastapi import WebSocket, WebSocketDisconnect
from app.clients.redis import redis_client

logger = logging.getLogger("app.services.websocket_manager")


class WebSocketManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total: {len(self.active_connections)}")
        try:
            while True:
                # Keep the connection open by waiting for messages
                # We don't expect messages from client, but this detects disconnection
                await websocket.receive_text()
        except WebSocketDisconnect:
            self.disconnect(websocket)
        except Exception as e:
            logger.warning(f"WebSocket connection error: {e}")
            self.disconnect(websocket)

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            logger.info(f"WebSocket disconnected. Total: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.warning(f"Failed to send to websocket: {e}")
                # We might want to remove dead connections here

    async def start_broadcasting(self):
        """
        Listen to Redis Stream (all events) and broadcast to WS clients.
        Using XREAD (Fan-out) so every API instance gets the message to broadcast to its connected clients.
        """
        logger.info("WebSocket broadcaster started.")
        last_id = "$" # Only new messages
        
        while True:
            try:
                if not redis_client.client:
                    await asyncio.sleep(1)
                    continue
                    
                # Read from "linkedin_events"
                # Reduced block to 1s to allow more frequent loop cycles/check-ins
                response = await redis_client.client.xread(
                    streams={"linkedin_events": last_id},
                    count=20,
                    block=1000
                )
                
                if response:
                    for stream, messages in response:
                        for message_id, message_data in messages:
                            last_id = message_id
                            data_str = message_data.get("data")
                            if data_str:
                                try:
                                    event_dict = json.loads(data_str)
                                    await self.broadcast(event_dict)
                                except:
                                    pass
                    
                    # Explicitly yield to let other high-priority tasks run
                    await asyncio.sleep(0)
                        
            except Exception as e:
                logger.exception("Error in WebSocket broadcaster")
                await asyncio.sleep(1)

websocket_manager = WebSocketManager()
