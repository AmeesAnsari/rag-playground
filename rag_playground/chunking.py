"""Split markdown files into passages at ``##`` headings.

Splitting on document structure keeps each passage about one idea, which
matters more for retrieval quality than hitting an exact chunk size.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List

HEADING = re.compile(r"^(#{1,2})\s+(.*)$")


@dataclass(frozen=True)
class Chunk:
    id: str  # "<file stem>#<section slug>", stable across runs
    source: str  # file name
    title: str  # "<doc title> › <section heading>"
    text: str


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "section"


def chunk_markdown(name: str, markdown: str) -> List[Chunk]:
    """Return one chunk per ``##`` section; text before the first ``##`` is the intro."""
    doc_title = Path(name).stem
    sections: list[tuple[str, list[str]]] = [("intro", [])]

    for line in markdown.splitlines():
        match = HEADING.match(line)
        if match and len(match.group(1)) == 1:
            doc_title = match.group(2).strip()
            continue
        if match and len(match.group(1)) == 2:
            sections.append((match.group(2).strip(), []))
            continue
        sections[-1][1].append(line)

    chunks = []
    stem = Path(name).stem
    for heading, lines in sections:
        body = "\n".join(lines).strip()
        if not body:
            continue
        chunks.append(
            Chunk(
                id=f"{stem}#{slugify(heading)}",
                source=name,
                title=f"{doc_title} › {heading}",
                text=f"{heading}\n{body}",
            )
        )
    return chunks


def load_corpus(folder: Path) -> List[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(Path(folder).glob("*.md")):
        chunks.extend(chunk_markdown(path.name, path.read_text(encoding="utf-8")))
    return chunks


def tokenize(text: str) -> List[str]:
    """Lower-case word tokens; keeps IDs like ``mcp-session-id`` and ``hit@k`` intact enough to match."""
    return re.findall(r"[a-z0-9]+(?:[-_@.][a-z0-9]+)*", text.lower())


def iter_texts(chunks: Iterable[Chunk]) -> List[str]:
    return [c.text for c in chunks]
