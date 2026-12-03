import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response, UploadFile, status

from app.api.deps import CurrentUserDep, DbSessionDep, RateLimiterDep, ServiceContextDep
from app.core.errors import AppError
from app.schemas.common import Page, PageParams
from app.schemas.documents import DocumentOut, DocumentPreview
from app.services.documents import DocumentService, document_to_out

router = APIRouter(prefix="/documents", tags=["documents"])

_CHUNK = 1024 * 1024
#: Allowance for multipart framing on top of the file itself.
_MULTIPART_OVERHEAD = 64 * 1024


def _too_large(limit_mb: int) -> AppError:
    return AppError(
        f"The file is larger than the {limit_mb} MB limit.",
        code="file_too_large",
        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
    )


@router.post("", response_model=DocumentOut, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    request: Request,
    file: UploadFile,
    user: CurrentUserDep,
    session: DbSessionDep,
    ctx: ServiceContextDep,
    limiter: RateLimiterDep,
) -> DocumentOut:
    settings = ctx.settings
    limit = settings.max_upload_bytes
    # Cheap early rejection; the streamed read below is the authoritative check.
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit + _MULTIPART_OVERHEAD:
        raise _too_large(settings.max_upload_size_mb)
    limiter.hit(f"upload:{user.id}", settings.upload_rate_limit_per_hour, 3600)

    buffer = bytearray()
    while chunk := await file.read(_CHUNK):
        buffer.extend(chunk)
        if len(buffer) > limit:
            raise _too_large(settings.max_upload_size_mb)
    document = await DocumentService(session, ctx).upload(
        user.id, file.filename, file.content_type, bytes(buffer)
    )
    return document_to_out(document)


@router.get("", response_model=Page[DocumentOut])
async def list_documents(
    user: CurrentUserDep,
    session: DbSessionDep,
    page: Annotated[PageParams, Depends()],
    status_filter: Annotated[
        Literal["processing", "ready", "failed"] | None, Query(alias="status")
    ] = None,
) -> Page[DocumentOut]:
    return await DocumentService(session).list_documents(user.id, page, status_filter)


@router.get("/{document_id}", response_model=DocumentOut)
async def get_document(
    document_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep
) -> DocumentOut:
    return document_to_out(await DocumentService(session).get_owned(user.id, document_id))


@router.get("/{document_id}/preview", response_model=DocumentPreview)
async def preview_document(
    document_id: uuid.UUID,
    user: CurrentUserDep,
    session: DbSessionDep,
    page: Annotated[PageParams, Depends()],
) -> DocumentPreview:
    service = DocumentService(session)
    return await service.preview(await service.get_owned(user.id, document_id), page)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: uuid.UUID, user: CurrentUserDep, session: DbSessionDep, ctx: ServiceContextDep
) -> Response:
    service = DocumentService(session, ctx)
    await service.delete(await service.get_owned(user.id, document_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
