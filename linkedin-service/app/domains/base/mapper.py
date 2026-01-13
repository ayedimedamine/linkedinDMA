def to_dict(entity):
    return entity.dict() if hasattr(entity, "dict") else dict(entity)
