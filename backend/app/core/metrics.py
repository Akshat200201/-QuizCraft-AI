"""Minimal in-process metrics in Prometheus text format (BRD §15 observability).

Deliberately dependency-free and low-cardinality: HTTP metrics use the route
template (``/api/v1/quizzes/{quiz_id}``), never raw paths or user identifiers.
Counters are per process; a multi-instance deployment should scrape each
instance (or swap in prometheus_client) — see docs/operations.md.
"""

import threading
from collections import defaultdict

Labels = tuple[tuple[str, str], ...]


class _Registry:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[str, dict[Labels, float]] = defaultdict(lambda: defaultdict(float))
        self._help: dict[str, str] = {}

    def inc(self, name: str, help_text: str, amount: float = 1.0, **labels: str) -> None:
        key = tuple(sorted(labels.items()))
        with self._lock:
            self._help.setdefault(name, help_text)
            self._counters[name][key] += amount

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()

    def value(self, name: str, **labels: str) -> float:
        with self._lock:
            return self._counters.get(name, {}).get(tuple(sorted(labels.items())), 0.0)

    def render(self) -> str:
        lines: list[str] = []
        with self._lock:
            for name in sorted(self._counters):
                kind = "counter" if name.endswith("_total") else "untyped"
                lines.append(f"# HELP {name} {self._help.get(name, name)}")
                lines.append(f"# TYPE {name} {kind}")
                for labels, value in sorted(self._counters[name].items()):
                    rendered = ",".join(f'{k}="{_escape(v)}"' for k, v in labels)
                    suffix = f"{{{rendered}}}" if rendered else ""
                    lines.append(f"{name}{suffix} {value:g}")
        return "\n".join(lines) + "\n"


def _escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


metrics = _Registry()


def record_http(method: str, route: str, status_code: int, duration_s: float) -> None:
    status_class = f"{status_code // 100}xx"
    metrics.inc(
        "http_requests_total",
        "HTTP requests by route and status class.",
        method=method,
        route=route,
        status=status_class,
    )
    metrics.inc(
        "http_request_duration_seconds_sum",
        "Total request time by route.",
        duration_s,
        method=method,
        route=route,
    )
    metrics.inc(
        "http_request_duration_seconds_count",
        "Request count for duration average.",
        method=method,
        route=route,
    )


def record_generation(
    outcome: str, code: str = "", input_tokens: int = 0, output_tokens: int = 0
) -> None:
    metrics.inc(
        "generation_jobs_total", "Quiz generation jobs by outcome.", outcome=outcome, code=code
    )
    if input_tokens:
        metrics.inc("llm_tokens_total", "LLM tokens used.", input_tokens, direction="input")
    if output_tokens:
        metrics.inc("llm_tokens_total", "LLM tokens used.", output_tokens, direction="output")


def record_document(outcome: str, code: str = "") -> None:
    metrics.inc(
        "document_processing_total",
        "Document extraction runs by outcome.",
        outcome=outcome,
        code=code,
    )
