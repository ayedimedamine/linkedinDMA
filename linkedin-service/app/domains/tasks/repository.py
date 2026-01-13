from typing import Dict, Any, Optional
from datetime import datetime
from bson import ObjectId


class TasksRepository:
    def __init__(self, db):
        self._col = db.get_collection("tasks")

    def create(self, user_id: str, domain: str) -> str:
        doc: Dict[str, Any] = {
            "user_id": str(user_id),
            "domain": str(domain),
            "status": "queued",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        res = self._col.insert_one(doc)
        return str(res.inserted_id)

    def update(self, task_id: str, **fields):
        fields["updated_at"] = datetime.utcnow()
        oid = ObjectId(task_id) if not isinstance(task_id, ObjectId) else task_id
        self._col.update_one({"_id": oid}, {"$set": fields})

    def get(self, task_id: str) -> Optional[Dict[str, Any]]:
        oid = ObjectId(task_id) if not isinstance(task_id, ObjectId) else task_id
        return self._col.find_one({"_id": oid})
