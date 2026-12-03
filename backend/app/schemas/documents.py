import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

DocumentStatus = Literal["processing", "ready", "failed"]


class DocumentOut(BaseModel):
    id: uuid.UUID
    filename: str
    file_kind: str
    file_size: int
    status: DocumentStatus
    error_code: str | None
    error_message: str | None
    page_count: int | None
    section_count: int | None
    char_count: int | None
    truncated: bool
    created_at: datetime
    processed_at: datetime | None


class DocumentSectionPreview(BaseModel):
    index: int
    page: int | None
    heading: str | None
    content: str
    char_count: int
    clipped: bool


class DocumentPreview(BaseModel):
    document: DocumentOut
    sections: list[DocumentSectionPreview]
    total_sections: int
    page: int
    page_size: int
