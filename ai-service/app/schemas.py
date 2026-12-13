import uuid

from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    run_id: uuid.UUID | None = None
    question: str = Field(min_length=1, max_length=2000)
    history: list[dict[str, str]] = Field(default_factory=list, max_length=4)
    version_ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
