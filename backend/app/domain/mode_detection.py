"""Heuristic technical / non-technical detection for Auto mode (BRD §8.3).

Cheap and deterministic so the detected mode can be shown to the user *before*
generation; the user can always override it. Strong terms are unambiguous
technology words; weak terms ("code", "class", "index") only count in combination,
so topics like "code of conduct" or "class struggle" stay non-technical.
"""

import re
from dataclasses import dataclass

from app.domain.enums import QuizMode

_STRONG_TERMS = frozenset(
    {
        "python", "java", "javascript", "typescript", "golang", "rust", "kotlin", "swift",
        "c++", "c#", "php", "ruby", "scala", "bash", "nodejs", "node.js", "sql",
        "postgres", "postgresql", "mysql", "sqlite", "mongodb", "redis", "kafka", "docker",
        "kubernetes", "terraform", "aws", "azure", "gcp", "linux", "git", "react",
        "next.js", "nextjs", "angular", "vue", "django", "flask", "fastapi", "spring boot",
        "express.js", "graphql", "html", "css", "tailwind", "webpack", "algorithm",
        "algorithms", "data structure", "data structures", "recursion", "big-o",
        "compiler", "multithreading", "programming", "coding", "debugging",
        "object-oriented", "oop", "regex", "machine learning", "neural network", "devops",
        "ci/cd", "microservices", "system design", "linked list", "binary tree",
        "hash map", "unit testing", "rest api", "api design", "software engineering",
    }
)  # fmt: skip
_WEAK_TERMS = frozenset(
    {
        "code", "class", "classes", "function", "functions", "index", "indexes", "query",
        "queries", "loop", "loops", "variable", "variables", "array", "arrays", "api",
        "apis", "library", "framework", "software", "database", "databases",
        "complexity", "async", "concurrency", "pointer", "pointers", "server", "cloud",
        "network", "networking", "security", "testing", "data",
    }
)  # fmt: skip
_CODE_PATTERN = re.compile(
    r"(\bdef \w+\(|\bfunction\s*\w*\(|=>|\bSELECT\b.+\bFROM\b|\bconsole\.log\(|\bprint\()",
    re.I,
)


@dataclass(frozen=True)
class ModeSuggestion:
    mode: QuizMode
    confidence: float
    matched_terms: list[str]


def _matches(text: str, terms: frozenset[str]) -> list[str]:
    return sorted(t for t in terms if re.search(rf"(?<![\w.+#-]){re.escape(t)}(?![\w+#-])", text))


def detect_mode(*texts: str | None) -> ModeSuggestion:
    combined = " ".join(t for t in texts if t).lower()
    strong = _matches(combined, _STRONG_TERMS)
    weak = _matches(combined, _WEAK_TERMS)
    score = 2 * len(strong) + len(weak) + (2 if _CODE_PATTERN.search(combined) else 0)
    if score >= 2:
        confidence = min(0.95, 0.55 + 0.08 * score)
        return ModeSuggestion(QuizMode.TECHNICAL, round(confidence, 2), (strong + weak)[:8])
    return ModeSuggestion(QuizMode.NON_TECHNICAL, 0.7 if score == 0 else 0.55, [])
