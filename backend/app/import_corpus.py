import argparse
import json
from pathlib import Path

from pydantic import BaseModel
from sqlmodel import Session

from app.core.db import engine
from app.corpus.ingestion import CorpusInput, PassageInput, import_corpus


class BookSegment(BaseModel):
    kind: str
    text: str


class BookParagraph(BaseModel):
    segments: list[BookSegment]


class BookChapter(BaseModel):
    volume: int
    title: str
    source_url: str
    paragraphs: list[BookParagraph]


class BookExport(BaseModel):
    work: str
    author: str
    annotator: str
    chapters: list[BookChapter]

    def snapshots(self) -> list[CorpusInput]:
        if [chapter.volume for chapter in self.chapters] != list(range(1, 66)):
            raise ValueError("Expected volumes 1 through 65 in order")
        snapshots = []
        for chapter in self.chapters:
            section, separator, name = chapter.title.partition(" ")
            if not separator:
                raise ValueError(f"Invalid title for volume {chapter.volume}")
            segments = (
                segment
                for paragraph in chapter.paragraphs
                for segment in paragraph.segments
            )
            snapshots.append(
                CorpusInput.model_validate(
                    {
                        "work": self.work,
                        "author": self.author,
                        "volume": chapter.volume,
                        "section": section.split("・", 1)[-1],
                        "chapter": name,
                        "source_url": chapter.source_url,
                        "scope": f"{self.annotator}注本 · 简体转换",
                        "passages": [
                            PassageInput.model_validate(
                                {**segment.model_dump(), "sequence": sequence}
                            )
                            for sequence, segment in enumerate(segments, 1)
                        ],
                    }
                )
            )
        return snapshots


def main() -> None:
    parser = argparse.ArgumentParser(description="Import corpus JSON")
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    source = json.loads(args.source.read_text(encoding="utf-8-sig"))
    snapshots = (
        BookExport.model_validate(source).snapshots()
        if isinstance(source, dict) and "chapters" in source
        else [CorpusInput.model_validate(source)]
    )
    with Session(engine) as session:
        created = sum(import_corpus(session, snapshot) for snapshot in snapshots)
        session.commit()
    print(f"Imported: {created}; already present: {len(snapshots) - created}")  # noqa: T201


if __name__ == "__main__":
    main()
