from enum import StrEnum


class QuestionType(StrEnum):
    SINGLE_CHOICE = "single_choice"
    MULTIPLE_SELECT = "multiple_select"
    TRUE_FALSE = "true_false"
    SHORT_ANSWER = "short_answer"


#: Types graded deterministically by the backend (FR-RESULT-01).
AUTO_GRADED_TYPES = frozenset(
    {QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_SELECT, QuestionType.TRUE_FALSE}
)
OPTION_TYPES = frozenset({QuestionType.SINGLE_CHOICE, QuestionType.MULTIPLE_SELECT})


class RequestedQuestionType(StrEnum):
    """Types a user can ask for. Scenario MCQ is stored as single_choice + variant 'scenario'."""

    SINGLE_CHOICE = "single_choice"
    MULTIPLE_SELECT = "multiple_select"
    TRUE_FALSE = "true_false"
    SCENARIO_MCQ = "scenario_mcq"
    SHORT_ANSWER = "short_answer"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class QuizMode(StrEnum):
    TECHNICAL = "technical"
    NON_TECHNICAL = "non_technical"
    AUTO = "auto"


class SourceType(StrEnum):
    TOPIC = "topic"
    DOCUMENT = "document"


class QuizStatus(StrEnum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class JobStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class Variant(StrEnum):
    """Question style/focus. Technical variants never imply code was executed."""

    STANDARD = "standard"
    SCENARIO = "scenario"
    # Technical
    CONCEPTS = "concepts"
    CODE_OUTPUT = "code_output"
    CODE_COMPREHENSION = "code_comprehension"
    DEBUGGING = "debugging"
    SQL_REASONING = "sql_reasoning"
    BEST_PRACTICES = "best_practices"
    PROGRAMMING_PROBLEM = "programming_problem"
    # Non-technical
    KNOWLEDGE_CHECK = "knowledge_check"
    DEFINITIONS = "definitions"
    PROCESS_STEPS = "process_steps"
    APPLICATION = "application"
    READING_COMPREHENSION = "reading_comprehension"


TECHNICAL_FOCUS = frozenset(
    {
        Variant.CONCEPTS,
        Variant.CODE_OUTPUT,
        Variant.CODE_COMPREHENSION,
        Variant.DEBUGGING,
        Variant.SQL_REASONING,
        Variant.BEST_PRACTICES,
        Variant.PROGRAMMING_PROBLEM,
    }
)
NON_TECHNICAL_FOCUS = frozenset(
    {
        Variant.KNOWLEDGE_CHECK,
        Variant.DEFINITIONS,
        Variant.SCENARIO,
        Variant.PROCESS_STEPS,
        Variant.APPLICATION,
        Variant.READING_COMPREHENSION,
    }
)
#: Variants whose question must include a code (or SQL) snippet.
CODE_VARIANTS = frozenset(
    {Variant.CODE_OUTPUT, Variant.CODE_COMPREHENSION, Variant.DEBUGGING, Variant.SQL_REASONING}
)
