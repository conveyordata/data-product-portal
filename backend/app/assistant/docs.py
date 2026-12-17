import re
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from threading import Lock
from typing import Iterator, Sequence

import numpy as np

from app.core.embed.model import get_text_embedding_model
from app.settings import settings

_FRONT_MATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
_TITLE = re.compile(r"^title:\s*(.+)$", re.MULTILINE)
_HEADING = re.compile(r"^(#{1,4})\s+(.+?)\s*$")


@dataclass(frozen=True)
class DocSection:
    page: str
    heading: str
    url: str
    text: str


class DocsIndex:
    def __init__(self, sections: Sequence[DocSection]) -> None:
        self.sections = sections
        self._model = get_text_embedding_model()
        self._embeddings = np.array(
            list(
                self._model.embed(
                    (f"{s.page}: {s.heading}\n{s.text}" for s in sections),
                    batch_size=1,
                )
            )
        )

    def search(self, query: str, limit: int) -> list[DocSection]:
        if not self.sections:
            return []
        scores = self._embeddings @ next(iter(self._model.embed([query])))
        return [self.sections[i] for i in np.argsort(-scores)[:limit]]


_build_lock = Lock()


def get_docs_index() -> DocsIndex:
    with _build_lock:
        return _docs_index()


@cache
def _docs_index() -> DocsIndex:
    return DocsIndex(list(read_sections(Path(settings.DOCS_DIR))))


def read_sections(root: Path) -> Iterator[DocSection]:
    for path in sorted([*root.rglob("*.md"), *root.rglob("*.mdx")]):
        if path.stem == "release-notes":
            continue
        yield from _page_sections(path.read_text(encoding="utf-8"), _url(path, root))


def _url(path: Path, root: Path) -> str:
    parts = list(path.relative_to(root).with_suffix("").parts)
    if len(parts) > 1 and parts[-1] == parts[-2]:
        parts.pop()
    return "/".join([settings.DOCS_URL.rstrip("/"), *parts])


def _page_sections(content: str, url: str) -> Iterator[DocSection]:
    front_matter = _FRONT_MATTER.match(content)
    title = _TITLE.search(front_matter.group(1)) if front_matter else None
    page = title.group(1) if title else ""
    heading, anchor = page, ""
    lines: list[str] = []
    slugs: Counter[str] = Counter()
    in_code = False

    def section() -> Iterator[DocSection]:
        if text := "\n".join(lines).strip():
            yield DocSection(page, heading, url + anchor, text)

    for line in _FRONT_MATTER.sub("", content).splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        match = None if in_code else _HEADING.match(line)
        if match is None:
            lines.append(line)
            continue
        yield from section()
        lines = []
        heading = match.group(2)
        page = page or heading
        slug = _slug(heading)
        repeated = f"-{slugs[slug]}" if slugs[slug] else ""
        slugs[slug] += 1
        anchor = "" if match.group(1) == "#" else f"#{slug}{repeated}"
    yield from section()


def _slug(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
