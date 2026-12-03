"""Deterministic stand-in provider for local development and automated tests.

Enabled only with ``AI_PROVIDER=stub`` (refused in production). It reads the
machine-readable <generation_plan> and <source_material> blocks from the prompt
and returns schema-conformant JSON. Every stub question is clearly labelled
"[Stub]" so it can never be mistaken for real AI output.
"""

import json
import re
from typing import Any

from app.integrations.llm import LLMRequest, LLMResponse

_PLAN = re.compile(r"<generation_plan>\s*(\{.*?\})\s*</generation_plan>", re.S)
_REQUEST = re.compile(r"<user_request>\s*(\{.*?\})\s*</user_request>", re.S)
_SECTION = re.compile(r'<section id="(S\d+)"[^>]*>\n(.*?)\n</section>', re.S)
_SENTENCE = re.compile(r"[^.!?\n]{20,200}[.!?]")
_STEMS = [
    "Which option best describes",
    "What is the main purpose of",
    "Which statement is accurate regarding",
    "How would you apply",
    "What commonly goes wrong with",
    "Which example illustrates",
    "Why does it matter to understand",
    "What distinguishes",
    "Which step comes first when dealing with",
    "What is a key benefit of",
    "Which risk is associated with",
]
_ASPECTS = [
    "core terminology", "historical background", "a common misconception", "practical use",
    "key trade-offs", "best practices", "typical mistakes", "underlying principles",
    "real-world examples", "limitations", "performance considerations", "ethical aspects",
    "measurement and evaluation", "the standard workflow", "edge cases", "related concepts",
    "the vocabulary", "decision criteria", "safety considerations", "cost factors",
    "quality checks", "team roles", "documentation", "future trends", "regulations",
    "tools and techniques", "the main components", "inputs and outputs", "dependencies",
    "success indicators", "failure modes",
]  # fmt: skip


class StubProvider:
    name = "stub"
    model = "stub-quizcraft-v1"

    async def generate(self, request: LLMRequest) -> LLMResponse:
        plan_match = _PLAN.search(request.user_content)
        plan: dict[str, Any] = json.loads(plan_match.group(1)) if plan_match else {"slots": []}
        req_match = _REQUEST.search(request.user_content)
        user: dict[str, Any] = json.loads(req_match.group(1)) if req_match else {}
        topic = str(user.get("topic") or user.get("title_hint") or "the material")[:80]
        sections = _SECTION.findall(request.user_content)
        avoid = len(plan.get("avoid_prompts", []))

        questions = [
            self._question(slot, topic, sections, salt=avoid + i)
            for i, slot in enumerate(plan.get("slots", []))
        ]
        body = {
            "detected_mode": plan.get("mode", "non_technical")
            if plan.get("mode") in ("technical", "non_technical")
            else "non_technical",
            "quiz_title": f"[Stub] {topic} quiz",
            "questions": questions,
        }
        text = json.dumps(body)
        return LLMResponse(text=text, model=self.model, input_tokens=0, output_tokens=0)

    def _question(
        self, slot: dict[str, Any], topic: str, sections: list[tuple[str, str]], salt: int
    ) -> dict[str, Any]:
        n = int(slot["number"])
        q_type = slot["type"]
        difficulty = slot["difficulty"]
        variant = slot.get("variant") or "standard"
        source = {"section_id": "", "supporting_excerpt": ""}
        stem = _STEMS[salt % len(_STEMS)].replace("{x}", topic)
        fact = f"{_ASPECTS[salt % len(_ASPECTS)]} of {topic}"
        if sections:
            section_id, content = sections[(salt) % len(sections)]
            sentence = _SENTENCE.search(content)
            excerpt = (sentence.group(0) if sentence else content[:120]).strip()
            source = {"section_id": section_id, "supporting_excerpt": excerpt}
            fact = excerpt[:120]
        q: dict[str, Any] = {
            "number": n,
            "type": q_type,
            "variant": variant,
            "difficulty": difficulty,
            "prompt": f"[Stub] {stem} {fact}?",
            "context": "[Stub] A short scenario for practice." if variant == "scenario" else "",
            "code_language": "",
            "code_snippet": "",
            "options": [],
            "correct_option_ids": [],
            "correct_boolean": False,
            "model_answer": "",
            "rubric": [],
            "explanation": f"[Stub] Placeholder explanation for question {salt + 1}.",
            "source": source,
        }
        if q_type == "single_choice":
            q["options"] = [
                {"id": c, "text": f"[Stub] Option {c.upper()} for question {salt + 1}"}
                for c in "abcd"
            ]
            q["correct_option_ids"] = ["abcd"[salt % 4]]
        elif q_type == "multiple_select":
            q["prompt"] += " Select all that apply."
            q["options"] = [
                {"id": c, "text": f"[Stub] Choice {c.upper()} for question {salt + 1}"}
                for c in "abcd"
            ]
            q["correct_option_ids"] = ["a", "c"]
        elif q_type == "true_false":
            q["prompt"] = f"[Stub] Q{salt + 1} ({difficulty}): True or false — {fact}."
            q["correct_boolean"] = salt % 2 == 0
        else:
            q["model_answer"] = f"[Stub] Model answer for question {salt + 1}."
            q["rubric"] = ["[Stub] Mentions the key idea", "[Stub] Gives an example"]
        return q
