from app.clients.mongodb import db
from datetime import datetime
from typing import Dict, Any, Optional, List
import logging
from pymongo import UpdateOne

logger = logging.getLogger("app.services.state_store")

class StateStore:
    def __init__(self):
        self.collection_name = "task_states"

    @property
    def collection(self):
        return db.get_db()[self.collection_name]

    async def update_step_state(
        self,
        trace_id: str,
        user_id: str,
        step_name: str,
        status: str,
        input_data: Optional[Dict[str, Any]] = None,
        output_data: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None
    ):
        """
        Upsert the state of a specific step in a workflow.
        Structure:
        {
            trace_id: "...",
            user_id: "...",
            steps: {
                "fetch_bio": { status: "completed", input: {...}, output: {...}, ... },
                "transform_bio": { ... }
            },
            last_updated: ...
        }
        """
        update_fields = {
            f"steps.{step_name}.status": status,
            f"steps.{step_name}.updated_at": datetime.utcnow()
        }
        
        if input_data:
            update_fields[f"steps.{step_name}.input"] = input_data
        if output_data:
            update_fields[f"steps.{step_name}.output"] = output_data
        if error:
            update_fields[f"steps.{step_name}.error"] = error
            
        # Also always update root level metadata
        update_fields["last_updated"] = datetime.utcnow()
        update_fields["user_id"] = user_id

        # Prepare timeline entry
        timeline_entry = {
            "status": status,
            "timestamp": datetime.utcnow(),
            "error": error
        }
        
        # Combine $set and $push
        operations = {
            "$set": update_fields,
            "$push": {f"steps.{step_name}.timeline": timeline_entry}
        }

        try:
            await self.collection.update_one(
                {"trace_id": trace_id},
                operations,
                upsert=True
            )
            logger.debug(f"Updated state for {trace_id}:{step_name} -> {status}")
        except Exception as e:
            logger.exception(f"Failed to update state for {trace_id}")

    async def get_state(self, trace_id: str) -> Optional[Dict[str, Any]]:
        return await self.collection.find_one({"trace_id": trace_id})
    
    async def get_user_activity(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        cursor = self.collection.find({"user_id": user_id}).sort("last_updated", -1).limit(limit)
        return await cursor.to_list(length=limit)

    async def add_event(self, trace_id: str, event_data: Dict[str, Any]):
        """
        Log a global event for the trace.
        """
        await self.collection.update_one(
            {"trace_id": trace_id},
            {"$push": {"events": event_data}},
            upsert=True
        )

state_store = StateStore()
