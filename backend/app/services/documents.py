"""Document upload, background extraction, preview and deletion (FR-DOC-*)."""

import asyncio
import hashlib
import logging
import time
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFoundError
from app.core.metrics import record_document
from app.documents.extraction import ExtractionError, extract_document
from app.documents.validation import UploadRejectedError, detect_file
from app.models.document import Document, DocumentSection
from app.schemas.common import Page, PageParams
from app.schemas.documents import DocumentOut, DocumentPreview, DocumentSectionPreview
from app.services.context import ServiceContext
from app.storage.base import StorageError

logger = logging.getLogger(__name__)

PREVIEW_CLIP_CHARS = 1500


def document_to_out(document: Document) -> DocumentOut:
    meta = document.extraction_meta_json or {}
    return DocumentOut(
        id=document.id,
        filename=document.original_filename,
        file_kind=document.file_kind,
        file_size=document.file_size,
        status=document.processing_status,
        error_code=document.error_code,
        error_message=document.error_message_safe,
        page_count=document.page_count,
        section_count=document.section_count,
        char_count=document.char_count,
        truncated=bool(meta.get("truncated")),
        created_at=document.created_at,
        processed_at=document.processed_at,
    )


def _token_estimate(text: str) -> int:
    return max(1, len(text) // 4)


class DocumentService:
    def __init__(self, session: AsyncSession, ctx: ServiceContext | None = None) -> None:
        self.session = session
        self.ctx = ctx

    @property
    def _ctx(self) -> ServiceContext:
        if self.ctx is None:
            raise RuntimeError("DocumentService needs a ServiceContext for this operation")
        return self.ctx

    async def get_owned(self, user_id: uuid.UUID, document_id: uuid.UUID) -> Document:
        document = await self.session.get(Document, document_id)
        if document is None or document.user_id != user_id or document.deleted_at is not None:
            raise NotFoundError("Document not found.")
        return document

    async def upload(
        self, user_id: uuid.UUID, filename: str | None, declared_mime: str | None, data: bytes
    ) -> Document:
        try:
            detected = detect_file(filename, declared_mime, data)
        except UploadRejectedError as exc:
            raise AppError(exc.message, code=exc.code, status_code=422) from exc

        document_id = uuid.uuid4()
        key = f"documents/{user_id}/{document_id}"
        try:
            await self._ctx.storage.save(key, data)
        except StorageError as exc:
            logger.error("document_store_failed", extra={"error_type": str(exc)})
            raise AppError(
                "We couldn't store your file. Please try again.",
                code="storage_unavailable",
                status_code=503,
            ) from exc

        document = Document(
            id=document_id,
            user_id=user_id,
            original_filename=detected.filename,
            file_kind=detected.kind,
            mime_type=detected.mime_type,
            file_size=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            storage_key=key,
            processing_status="processing",
            extraction_meta_json={},
        )
        self.session.add(document)
        try:
            await self.session.commit()
        except Exception:
            await self._ctx.storage.delete(key)
            raise
        logger.info(
            "document_uploaded",
            extra={"document_id": str(document_id), "kind": detected.kind, "size": len(data)},
        )
        self.schedule(document_id)
        return document

    def schedule(self, document_id: uuid.UUID) -> None:
        ctx = self._ctx
        ctx.runner.submit(f"document:{document_id}", lambda: process_document(ctx, document_id))

    async def list_documents(
        self, user_id: uuid.UUID, page: PageParams, status: str | None = None
    ) -> Page[DocumentOut]:
        base = select(Document).where(Document.user_id == user_id, Document.deleted_at.is_(None))
        if status:
            base = base.where(Document.processing_status == status)
        total = await self.session.scalar(select(func.count()).select_from(base.subquery()))
        rows = await self.session.scalars(
            base.order_by(Document.created_at.desc()).offset(page.offset).limit(page.page_size)
        )
        return Page(
            items=[document_to_out(d) for d in rows],
            page=page.page,
            page_size=page.page_size,
            total=int(total or 0),
        )

    async def preview(self, document: Document, page: PageParams) -> DocumentPreview:
        total = await self.session.scalar(
            select(func.count(DocumentSection.id)).where(DocumentSection.document_id == document.id)
        )
        rows = await self.session.scalars(
            select(DocumentSection)
            .where(DocumentSection.document_id == document.id)
            .order_by(DocumentSection.section_index)
            .offset(page.offset)
            .limit(page.page_size)
        )
        sections = [
            DocumentSectionPreview(
                index=s.section_index,
                page=s.page_number,
                heading=s.heading,
                content=s.content[:PREVIEW_CLIP_CHARS],
                char_count=s.char_count,
                clipped=len(s.content) > PREVIEW_CLIP_CHARS,
            )
            for s in rows
        ]
        return DocumentPreview(
            document=document_to_out(document),
            sections=sections,
            total_sections=int(total or 0),
            page=page.page,
            page_size=page.page_size,
        )

    async def delete(self, document: Document) -> None:
        """Soft-delete metadata, remove extracted text and the stored file (FR-DOC-11).

        Quizzes generated from the document keep their questions; their source shows
        as unavailable.
        """
        key = document.storage_key
        document.deleted_at = datetime.now(UTC)
        document.storage_key = None
        await self.session.execute(
            delete(DocumentSection).where(DocumentSection.document_id == document.id)
        )
        await self.session.commit()
        if key:
            try:
                await self._ctx.storage.delete(key)
            except StorageError:
                logger.warning(
                    "document_file_delete_failed", extra={"document_id": str(document.id)}
                )
        logger.info("document_deleted", extra={"document_id": str(document.id)})


# --------------------------------------------------------------------------- processing


async def _fail(ctx: ServiceContext, document_id: uuid.UUID, code: str, message: str) -> None:
    async with ctx.session_factory() as session:
        await session.execute(
            update(Document)
            .where(Document.id == document_id)
            .values(
                processing_status="failed",
                error_code=code,
                error_message_safe=message[:500],
                processed_at=datetime.now(UTC),
            )
        )
        await session.commit()
    record_document("failed", code)
    logger.warning(
        "document_processing_failed", extra={"document_id": str(document_id), "code": code}
    )


async def process_document(ctx: ServiceContext, document_id: uuid.UUID) -> None:
    started = time.perf_counter()
    async with ctx.session_factory() as session:
        document = await session.get(Document, document_id)
        if (
            document is None
            or document.deleted_at is not None
            or document.processing_status != "processing"
            or not document.storage_key
        ):
            return
        kind, key = document.file_kind, document.storage_key

    try:
        data = await ctx.storage.load(key)
    except StorageError:
        await _fail(ctx, document_id, "storage_unavailable", "The uploaded file could not be read.")
        return

    settings = ctx.settings
    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(
                extract_document,
                kind,
                data,
                max_pages=settings.max_pdf_pages,
                max_chars=settings.max_extracted_chars,
            ),
            timeout=settings.document_processing_timeout_seconds,
        )
    except ExtractionError as exc:
        await _fail(ctx, document_id, exc.code, exc.message)
        return
    except TimeoutError:
        await _fail(
            ctx, document_id, "processing_timeout", "This document took too long to process."
        )
        return
    except Exception:
        logger.exception("document_extraction_crashed", extra={"document_id": str(document_id)})
        await _fail(ctx, document_id, "processing_failed", "We couldn't read this document.")
        return

    async with ctx.session_factory() as session:
        document = await session.get(Document, document_id, with_for_update=True)
        if document is None or document.deleted_at is not None:
            return
        await session.execute(
            delete(DocumentSection).where(DocumentSection.document_id == document_id)
        )
        session.add_all(
            DocumentSection(
                document_id=document_id,
                section_index=i,
                page_number=s.page,
                heading=s.heading[:300] if s.heading else None,
                content=s.content,
                char_count=len(s.content),
                token_estimate=_token_estimate(s.content),
            )
            for i, s in enumerate(result.sections)
        )
        document.processing_status = "ready"
        document.page_count = result.page_count
        document.section_count = len(result.sections)
        document.char_count = result.char_count
        document.extraction_meta_json = result.meta
        document.error_code = None
        document.error_message_safe = None
        document.processed_at = datetime.now(UTC)
        await session.commit()
    record_document("ready")
    logger.info(
        "document_processed",
        extra={
            "document_id": str(document_id),
            "sections": len(result.sections),
            "chars": result.char_count,
            "latency_ms": int((time.perf_counter() - started) * 1000),
        },
    )


async def recover_interrupted_documents(ctx: ServiceContext) -> int:
    async with ctx.session_factory() as session:
        result = await session.execute(
            update(Document)
            .where(Document.processing_status == "processing", Document.deleted_at.is_(None))
            .values(
                processing_status="failed",
                error_code="interrupted",
                error_message_safe="Processing was interrupted. Please upload the file again.",
                processed_at=datetime.now(UTC),
            )
        )
        await session.commit()
        return int(getattr(result, "rowcount", 0) or 0)
