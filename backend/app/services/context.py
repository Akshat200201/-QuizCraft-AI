"""Application-scoped collaborators shared by request handlers and background jobs."""

from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.integrations.factory import build_llm_provider
from app.integrations.llm import LLMProvider
from app.storage.base import FileStorage
from app.workers.runner import BackgroundRunner


@dataclass
class ServiceContext:
    settings: Settings
    session_factory: async_sessionmaker[AsyncSession]
    runner: BackgroundRunner
    storage: FileStorage
    # Tests may inject a provider; otherwise one is built from settings per job.
    provider_override: LLMProvider | None = field(default=None)

    def llm_provider(self) -> LLMProvider:
        return self.provider_override or build_llm_provider(self.settings)
