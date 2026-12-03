"""Deterministic generation plan: how many questions of each type and difficulty."""

from dataclasses import dataclass

from app.domain.enums import Difficulty, QuestionType, RequestedQuestionType, Variant


@dataclass(frozen=True)
class PlannedSlot:
    number: int
    question_type: QuestionType
    difficulty: Difficulty
    variant_hint: Variant | None


def allocate_counts(total: int, weights: dict[str, int]) -> dict[str, int]:
    """Split ``total`` by integer weights using the largest-remainder method.

    Every key with a positive weight is kept; ties are resolved by key order.
    """
    positive = {k: w for k, w in weights.items() if w > 0}
    if total <= 0 or not positive:
        return dict.fromkeys(weights, 0)
    weight_sum = sum(positive.values())
    exact = {k: total * w / weight_sum for k, w in positive.items()}
    counts = {k: int(v) for k, v in exact.items()}
    remainder = total - sum(counts.values())
    by_fraction = sorted(positive, key=lambda k: exact[k] - counts[k], reverse=True)
    for key in by_fraction[:remainder]:
        counts[key] += 1
    return {k: counts.get(k, 0) for k in weights}


def build_plan(
    count: int,
    difficulty_weights: dict[Difficulty, int],
    requested_types: list[RequestedQuestionType],
) -> list[PlannedSlot]:
    """Interleave difficulties and spread requested types evenly across slots."""
    diff_counts = allocate_counts(
        count, {d.value: difficulty_weights.get(d, 0) for d in Difficulty}
    )
    difficulties: list[Difficulty] = []
    for diff in Difficulty:
        difficulties.extend([diff] * diff_counts[diff.value])

    type_counts = allocate_counts(count, {t.value: 1 for t in requested_types})
    types: list[RequestedQuestionType] = []
    # Round-robin so each requested type appears early and the mix stays balanced.
    remaining = dict(type_counts)
    while len(types) < count:
        for t in requested_types:
            if remaining[t.value] > 0 and len(types) < count:
                types.append(t)
                remaining[t.value] -= 1

    slots: list[PlannedSlot] = []
    for index, (req_type, difficulty) in enumerate(zip(types, difficulties, strict=True)):
        if req_type is RequestedQuestionType.SCENARIO_MCQ:
            q_type, hint = QuestionType.SINGLE_CHOICE, Variant.SCENARIO
        else:
            q_type, hint = QuestionType(req_type.value), None
        slots.append(PlannedSlot(index + 1, q_type, difficulty, hint))
    return slots
