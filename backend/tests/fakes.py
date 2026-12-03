"""Test doubles for the LLM provider."""

import json
from collections.abc import Callable
from typing import Any

from app.integrations.llm import LLMRequest, LLMResponse


def mcq(
    number: int,
    prompt: str,
    *,
    difficulty: str = "easy",
    correct: str = "b",
    explanation: str = "Because B is right.",
    variant: str = "standard",
    source: dict[str, str] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    q: dict[str, Any] = {
        "number": number,
        "type": "single_choice",
        "variant": variant,
        "difficulty": difficulty,
        "prompt": prompt,
        "context": "",
        "code_language": "",
        "code_snippet": "",
        "options": [{"id": c, "text": f"Option {c} for {prompt}"} for c in "abcd"],
        "correct_option_ids": [correct],
        "correct_boolean": False,
        "model_answer": "",
        "rubric": [],
        "explanation": explanation,
        "source": source or {"section_id": "", "supporting_excerpt": ""},
    }
    q.update(extra)
    return q


def envelope(questions: list[dict[str, Any]], mode: str = "non_technical") -> str:
    return json.dumps({"detected_mode": mode, "quiz_title": "Test quiz", "questions": questions})


Step = str | Exception | Callable[[LLMRequest], str]


class ScriptedProvider:
    """Returns/raises the scripted steps in order; repeats the last step when exhausted."""

    name = "scripted"
    model = "scripted-model"

    def __init__(self, *steps: Step) -> None:
        self.steps = list(steps)
        self.requests: list[LLMRequest] = []

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        step = self.steps[min(len(self.requests) - 1, len(self.steps) - 1)]
        if isinstance(step, Exception):
            raise step
        text = step(request) if callable(step) else step
        return LLMResponse(text=text, model=self.model, input_tokens=10, output_tokens=20)
