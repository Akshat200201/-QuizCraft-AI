"""Source-section selection under a context budget and citation verification.

Citations are only marked "verified" when the quoted excerpt actually occurs in
the cited section (ignoring case/punctuation). Otherwise the reference is stored
as "unavailable" — never fabricated (FR-AI-09, FR-AI-10).
"""

import re
from dataclasses import dataclass

from app.domain.text import fingerprint
from app.schemas.questions import SourceReference

MIN_EXCERPT_CHARS = 12
MAX_STORED_EXCERPT_CHARS = 500
_WORD = re.compile(r"[a-z0-9]{4,}")
_STOPWORDS = frozenset(
    "about above after again against also because been before being between both could does "
    "doing during each from further have having here into more most other over same should "
    "some such than that their them then there these they this those through under until very "
    "what when where which while will with would your quiz questions question focus please "
    "only make".split()
)


@dataclass(frozen=True)
class SectionData:
    index: int
    page: int | None
    heading: str | None
    content: str

    @property
    def label(self) -> str:
        return f"S{self.index + 1}"


def _keywords(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOPWORDS}


def select_sections(
    sections: list[SectionData], budget_chars: int, focus_text: str = ""
) -> tuple[list[SectionData], bool]:
    """Pick sections that fit the budget. Returns (selected, was_truncated).

    Strategy: if everything fits, send everything. Otherwise spend up to half the
    budget on sections most relevant to the user's topic/instructions, then fill
    the rest with evenly spaced sections for coverage of the whole document.
    """
    total = sum(len(s.content) for s in sections)
    if total <= budget_chars:
        return list(sections), False

    chosen: dict[int, SectionData] = {}
    used = 0

    def take(section: SectionData) -> bool:
        nonlocal used
        if section.index in chosen or used + len(section.content) > budget_chars:
            return False
        chosen[section.index] = section
        used += len(section.content)
        return True

    keywords = _keywords(focus_text)
    if keywords:
        scored = sorted(
            sections,
            key=lambda s: len(keywords & _keywords(f"{s.heading or ''} {s.content}")),
            reverse=True,
        )
        for section in scored:
            if used >= budget_chars // 2:
                break
            if keywords & _keywords(f"{section.heading or ''} {section.content}"):
                take(section)

    remaining = [s for s in sections if s.index not in chosen]
    if remaining:
        avg = max(1, sum(len(s.content) for s in remaining) // len(remaining))
        slots = max(1, (budget_chars - used) // avg)
        step = max(1.0, len(remaining) / slots)
        position = 0.0
        while int(position) < len(remaining):
            take(remaining[int(position)])
            position += step

    return sorted(chosen.values(), key=lambda s: s.index), True


def verify_reference(
    section_id: str, excerpt: str, sections_by_label: dict[str, SectionData]
) -> SourceReference:
    section = sections_by_label.get(section_id.strip().upper())
    excerpt = excerpt.strip()
    if section is None or len(fingerprint(excerpt)) < MIN_EXCERPT_CHARS:
        return SourceReference(status="unavailable")
    if fingerprint(excerpt) not in fingerprint(section.content):
        return SourceReference(status="unavailable")
    return SourceReference(
        status="verified",
        section_index=section.index,
        page=section.page,
        heading=section.heading,
        excerpt=excerpt[:MAX_STORED_EXCERPT_CHARS],
    )
