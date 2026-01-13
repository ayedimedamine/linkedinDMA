from typing import Optional, Generic, TypeVar, List, Any
from pydantic import BaseModel, Field, ConfigDict


T = TypeVar("T", bound=BaseModel)


class BaseEntity(BaseModel):
    id: Optional[str]


class BasePaging(BaseModel):
    start: int
    count: int
    links: List[Any] = Field(default_factory=list)
    total: int


class BaseSnapshotElement(BaseModel, Generic[T]):
    snapshotData: List[T]
    snapshotDomain: str

    model_config = ConfigDict(arbitrary_types_allowed=True)


class BaseSnapshotResponse(BaseModel, Generic[T]):
    paging: BasePaging
    elements: List[BaseSnapshotElement[T]]

    model_config = ConfigDict(arbitrary_types_allowed=True)
