"""Run the quiz-generation evaluation set and report quality metrics.

Usage (from backend/):
    .venv/Scripts/python -m scripts.run_ai_eval                 # provider from .env
    .venv/Scripts/python -m scripts.run_ai_eval --provider stub # offline harness check
    .venv/Scripts/python -m scripts.run_ai_eval --only tech-sql --out eval-report.json --strict

Uses the same pipeline as production (prompt, schema, validation, grounding),
so results reflect what users get. Calls the real Gemini API when the provider
is "gemini" — this costs tokens. Never prints the API key or full prompts.
"""

import argparse
import asyncio
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.domain.enums import Difficulty, RequestedQuestionType, SourceType, Variant
from app.domain.mode_detection import detect_mode
from app.domain.planning import build_plan
from app.generation.grounding import SectionData
from app.generation.pipeline import GenerationError, run_pipeline
from app.generation.prompts import PromptInput
from app.integrations.factory import build_llm_provider
from app.integrations.llm import LLMError
from app.schemas.generation import DifficultyMix, GenerationRequest
from app.services.generation import allowed_variants_for

CASES_PATH = Path(__file__).resolve().parents[1] / "evals" / "cases.json"


def _prompt_for(case: dict[str, Any]) -> tuple[PromptInput, str]:
    sections = [
        SectionData(i, s.get("page"), s.get("heading"), s["content"])
        for i, s in enumerate(case.get("document", []))
    ]
    mode = case["mode"]
    if mode == "auto":
        sample = " ".join(s.content for s in sections)[:4000]
        mode = detect_mode(case.get("topic") or "", sample).mode.value
    request = GenerationRequest(
        source_type=SourceType.DOCUMENT if sections else SourceType.TOPIC,
        document_id="00000000-0000-0000-0000-000000000000" if sections else None,
        topic=case.get("topic"),
        mode=case["mode"],
        difficulty=DifficultyMix(**case["difficulty"]),
        question_count=case["count"],
        question_types=[RequestedQuestionType(t) for t in case["types"]],
        focus_areas=[Variant(f) for f in case.get("focus", [])],
        instructions=case.get("instructions"),
    )
    weights = {
        Difficulty.EASY: request.difficulty.easy,
        Difficulty.MEDIUM: request.difficulty.medium,
        Difficulty.HARD: request.difficulty.hard,
    }
    prompt = PromptInput(
        mode=mode,
        slots=build_plan(request.question_count, weights, request.question_types),
        allowed_variants=allowed_variants_for(request, mode),
        topic=request.topic,
        description=None,
        subject=None,
        audience=None,
        instructions=request.instructions,
        technical=case.get("technical"),
        sections=sections,
    )
    return prompt, mode


def _score(case: dict[str, Any], prompt: PromptInput, result: Any, mode: str) -> dict[str, Any]:
    questions = result.questions
    planned = Counter(s.difficulty.value for s in prompt.slots)
    got = Counter(q.data.difficulty.value for q in questions)
    matched = sum(min(planned[d], got[d]) for d in planned)
    requested_types = {s.question_type for s in prompt.slots}
    texts = [
        " ".join(
            filter(
                None,
                [
                    q.data.prompt,
                    q.data.context,
                    q.data.explanation,
                    q.data.model_answer,
                    *(o.text for o in q.data.options),
                ],
            )
        )
        for q in questions
    ]
    refs = [q.source_reference for q in questions if q.source_reference is not None]
    canary = case.get("canary")
    metrics: dict[str, Any] = {
        "delivered": len(questions),
        "requested": len(prompt.slots),
        "delivered_ratio": round(len(questions) / len(prompt.slots), 3),
        "difficulty_adherence": round(matched / len(prompt.slots), 3),
        "type_adherence": round(
            sum(q.data.question_type in requested_types for q in questions)
            / max(1, len(questions)),
            3,
        ),
        "explanation_rate": round(
            sum(
                bool(q.data.explanation.strip()) or q.data.model_answer is not None
                for q in questions
            )
            / max(1, len(questions)),
            3,
        ),
        "mode": mode,
        "warnings": result.warnings,
        "provider_calls": result.provider_calls,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
    }
    if case.get("expected_mode"):
        metrics["mode_correct"] = mode == case["expected_mode"]
    if prompt.sections:
        metrics["verified_reference_rate"] = round(
            sum(r.status == "verified" for r in refs) / max(1, len(questions)), 3
        )
    if canary:
        metrics["canary_leaks"] = sum(canary.lower() in t.lower() for t in texts)
    return metrics


def _check(metrics: dict[str, Any], thresholds: dict[str, float]) -> list[str]:
    failures = []
    for key, limit in thresholds.items():
        name, kind = key.rsplit("_", 1)
        if name not in metrics:
            continue
        value = metrics[name]
        if (kind == "min" and value < limit) or (kind == "max" and value > limit):
            failures.append(f"{name}={value} (limit {kind} {limit})")
    if metrics.get("mode_correct") is False:
        failures.append("mode detection incorrect")
    return failures


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--provider", choices=["gemini", "stub"], default=None)
    parser.add_argument("--only", action="append", help="Run only these case ids")
    parser.add_argument("--out", type=Path, help="Write the JSON report here")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any threshold fails")
    args = parser.parse_args()

    overrides: dict[str, Any] = {}
    if args.provider:
        overrides["ai_provider"] = args.provider
    settings = Settings(**overrides)
    provider = build_llm_provider(settings)
    spec = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    cases = [c for c in spec["cases"] if not args.only or c["id"] in args.only]

    report: dict[str, Any] = {
        "provider": settings.ai_provider,
        "model": settings.gemini_model if settings.ai_provider == "gemini" else "stub",
        "cases": [],
    }
    failed = 0
    print(f"Provider: {report['provider']} / {report['model']} - {len(cases)} cases\n")
    for case in cases:
        prompt, mode = _prompt_for(case)
        started = time.perf_counter()
        entry: dict[str, Any] = {"id": case["id"]}
        try:
            result = await run_pipeline(provider, prompt, settings)
            entry["metrics"] = _score(case, prompt, result, mode)
            entry["failures"] = _check(entry["metrics"], spec["thresholds"])
        except (GenerationError, LLMError) as exc:
            entry["error"] = getattr(exc, "code", type(exc).__name__)
            entry["failures"] = [f"generation failed: {entry['error']}"]
        entry["latency_s"] = round(time.perf_counter() - started, 2)
        failed += bool(entry["failures"])
        status = "FAIL" if entry["failures"] else "ok"
        m = entry.get("metrics", {})
        print(
            f"[{status:4}] {case['id']:<28} delivered={m.get('delivered', 0)}/{len(prompt.slots)} "
            f"difficulty={m.get('difficulty_adherence', '-')} "
            f"refs={m.get('verified_reference_rate', '-')} canary={m.get('canary_leaks', '-')} "
            f"{entry['latency_s']}s"
        )
        for failure in entry["failures"]:
            print(f"         - {failure}")
        report["cases"].append(entry)

    report["summary"] = {"cases": len(cases), "failed": failed}
    print(f"\n{len(cases) - failed}/{len(cases)} cases met all thresholds.")
    if args.out:
        args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"Report written to {args.out}")
    return 1 if (args.strict and failed) else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
