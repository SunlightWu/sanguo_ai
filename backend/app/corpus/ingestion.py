import hashlib
import uuid
from typing import Literal

from pydantic import BaseModel, HttpUrl, model_validator
from pydantic import Field as InputField
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session

from app.corpus.models import CorpusPassage, CorpusVersion


class PassageInput(BaseModel):
    sequence: int = InputField(gt=0)
    kind: Literal["main_text", "pei_annotation"]
    text: str = InputField(min_length=1)


class CorpusInput(BaseModel):
    work: str
    author: str
    volume: int = InputField(gt=0)
    section: str
    chapter: str
    source_url: HttpUrl
    scope: str
    passages: list[PassageInput] = InputField(min_length=1)

    @model_validator(mode="after")
    def validate_passages(self) -> CorpusInput:
        sequences = {passage.sequence for passage in self.passages}
        if len(sequences) != len(self.passages):
            raise ValueError("Duplicate passage sequence")
        if any(not passage.text.strip() for passage in self.passages):
            raise ValueError("Blank passage")
        return self


def import_corpus(session: Session, source: CorpusInput) -> bool:
    # 计算内容指纹前按段落序号排序，避免仅输入顺序不同就生成新版本。
    normalized = source.model_copy(
        update={
            "passages": sorted(source.passages, key=lambda passage: passage.sequence)
        }
    )
    fingerprint = hashlib.sha256(normalized.model_dump_json().encode()).hexdigest()
    version_id = uuid.uuid4()
    statement = (
        insert(CorpusVersion)
        .values(
            id=version_id,
            content_hash=fingerprint,
            **source.model_dump(mode="json", exclude={"passages"}),
        )
        .on_conflict_do_nothing(index_elements=["content_hash"])
        .returning(CorpusVersion.id)
    )
    if session.scalar(statement) is None:
        return False

    session.add_all(
        CorpusPassage(version_id=version_id, **passage.model_dump())
        for passage in normalized.passages
    )
    return True
