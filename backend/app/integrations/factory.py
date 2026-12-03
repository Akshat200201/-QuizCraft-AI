from app.core.config import Settings
from app.integrations.llm import LLMNotConfiguredError, LLMProvider


def build_llm_provider(settings: Settings) -> LLMProvider:
    """Create the configured provider. Raises LLMNotConfiguredError if unusable."""
    if settings.ai_provider == "stub":
        if settings.is_production:
            raise LLMNotConfiguredError("stub provider refused in production")
        from app.integrations.stub import StubProvider

        return StubProvider()

    api_key = settings.gemini_api_key.get_secret_value()
    if not api_key or api_key in {"replace_me", "changeme"} or not settings.gemini_model:
        raise LLMNotConfiguredError("GEMINI_API_KEY or GEMINI_MODEL missing")
    from app.integrations.gemini.client import GeminiProvider

    return GeminiProvider(api_key=api_key, model=settings.gemini_model)


def provider_identity(settings: Settings) -> tuple[str, str]:
    """(provider, model) recorded on jobs, without constructing a client."""
    if settings.ai_provider == "stub":
        return "stub", "stub-quizcraft-v1"
    return "gemini", settings.gemini_model
