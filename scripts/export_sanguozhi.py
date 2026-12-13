"""Export the Ancient-China-Books Sanguozhi ZIP as simplified Chinese JSON."""

import argparse
import json
import posixpath
import re
from pathlib import Path
from zipfile import ZipFile

from bs4 import BeautifulSoup, NavigableString, Tag
from opencc import OpenCC

SOURCE = "https://github.com/Ancient-China-Books/sanguozhi"


def export_book(archive: ZipFile) -> dict:
    to_simplified = OpenCC("t2s").convert
    toc_paths = [name for name in archive.namelist() if name.endswith("/OEBPS/toc.ncx")]
    if len(toc_paths) != 1:
        raise ValueError("Expected one OEBPS/toc.ncx in the source ZIP")
    toc_path = toc_paths[0]
    directory = posixpath.dirname(toc_path)
    toc = BeautifulSoup(archive.read(toc_path), "xml")
    chapters = []
    for point in toc.find_all("navPoint"):
        source = point.find("content", recursive=False)["src"]
        match = re.fullmatch(r"Text/(\d{3})\.htm", source)
        if not match or not 1 <= int(match[1]) <= 65:
            continue
        volume = int(match[1])
        label = point.find("navLabel", recursive=False).get_text(strip=True)
        page = BeautifulSoup(archive.read(f"{directory}/{source}"), "xml")
        article = page.select_one(".feature")
        if article is None:
            raise ValueError(f"Chapter container missing in {source}")
        paragraphs = []
        for paragraph in article.find_all("p", id=re.compile(r"^p\d+$")):
            segments = []
            for node in paragraph.descendants:
                if not isinstance(node, NavigableString):
                    continue
                value = str(node).strip()
                if not value:
                    continue
                is_note = any(
                    isinstance(parent, Tag) and "style7" in parent.get("class", "").split()
                    for parent in node.parents
                    if parent is not paragraph
                )
                kind = "pei_annotation" if is_note else "main_text"
                if segments and segments[-1]["kind"] == kind:
                    segments[-1]["text"] += value
                else:
                    segments.append({"kind": kind, "text": value})
            if segments:
                for segment in segments:
                    segment["text"] = to_simplified(segment["text"])
                paragraphs.append({"anchor": paragraph["id"], "segments": segments})
        if not paragraphs:
            raise ValueError(f"No numbered paragraphs in {source}")
        chapters.append({
            "volume": volume,
            "title": to_simplified(label),
            "source_url": f"{SOURCE}/blob/master/OEBPS/{source}",
            "paragraphs": paragraphs,
        })
    if [chapter["volume"] for chapter in chapters] != list(range(1, 66)):
        raise ValueError("Expected ordered, unique volumes 1 through 65")
    return {
        "work": "三国志",
        "author": "陈寿",
        "annotator": "裴松之",
        "source_url": SOURCE,
        "contents": [
            {"volume": chapter["volume"], "title": chapter["title"]}
            for chapter in chapters
        ],
        "chapters": chapters,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with ZipFile(args.archive) as archive:
        book = export_book(archive)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(book, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
