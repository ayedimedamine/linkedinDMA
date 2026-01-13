class CertificationsRepository:
    def __init__(self, db):
        self._col = db.get_collection("certifications") if db else None

    def insert(self, item):
        return self._col.insert_one(item).inserted_id

    def upsert(self, item):
        _id = item.get("_id")
        if _id is None:
            res = self._col.insert_one(item)
            return str(res.inserted_id)
        res = self._col.replace_one({"_id": _id}, item, upsert=True)
        if res.upserted_id:
            return str(res.upserted_id)
        return str(_id)

    def get(self, item_id):
        return self._col.find_one({"_id": item_id})
