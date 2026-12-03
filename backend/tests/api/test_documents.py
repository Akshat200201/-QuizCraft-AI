from typing import Any

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from tests.api.test_generation import generate
from tests.conftest import AppFactory, new_client, register
from tests.samples import make_pdf, sample_docx, sample_pdf, sample_txt

pytestmark = pytest.mark.db


async def upload(
    app: FastAPI, client: AsyncClient, name: str, data: bytes, mime: str = "application/pdf"
) -> dict[str, Any]:
    response = await client.post("/api/v1/documents", files={"file": (name, data, mime)})
    assert response.status_code == 202, response.text
    assert response.json()["status"] == "processing"
    await app.state.ctx.runner.drain()
    return dict((await client.get(f"/api/v1/documents/{response.json()['id']}")).json())


@pytest.mark.parametrize(
    ("name", "data", "mime", "kind"),
    [
        ("biology.pdf", sample_pdf(), "application/pdf", "pdf"),
        (
            "cells.docx",
            sample_docx(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "docx",
        ),
        ("earth.txt", sample_txt(), "text/plain", "txt"),
    ],
)
async def test_upload_and_preview(
    db_app: FastAPI, user_client: AsyncClient, name: str, data: bytes, mime: str, kind: str
) -> None:
    doc = await upload(db_app, user_client, name, data, mime)
    assert doc["status"] == "ready", doc
    assert doc["file_kind"] == kind and doc["filename"] == name
    assert doc["section_count"] >= 1
    preview = (await user_client.get(f"/api/v1/documents/{doc['id']}/preview")).json()
    assert preview["total_sections"] == doc["section_count"]
    assert preview["sections"][0]["content"]
    listing = (await user_client.get("/api/v1/documents")).json()
    assert listing["total"] == 1


async def test_rejected_uploads(user_client: AsyncClient) -> None:
    bad = await user_client.post(
        "/api/v1/documents", files={"file": ("x.pdf", b"not a pdf at all", "application/pdf")}
    )
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "file_type_mismatch"
    exe = await user_client.post(
        "/api/v1/documents", files={"file": ("x.exe", b"MZ\x00", "application/octet-stream")}
    )
    assert exe.json()["error"]["code"] == "unsupported_file_type"
    assert (await user_client.get("/api/v1/documents")).json()["total"] == 0


async def test_upload_size_limit(app_factory: AppFactory) -> None:
    app = await app_factory(max_upload_size_mb=1)
    async with new_client(app) as client:
        await register(client)
        big = b"%PDF-1.4\n" + b"0" * (1024 * 1024 + 10)
        response = await client.post(
            "/api/v1/documents", files={"file": ("big.pdf", big, "application/pdf")}
        )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "file_too_large"


async def test_scanned_pdf_fails_with_reason(db_app: FastAPI, user_client: AsyncClient) -> None:
    doc = await upload(db_app, user_client, "scan.pdf", make_pdf([[""]]))
    assert doc["status"] == "failed"
    assert doc["error_code"] == "no_extractable_text"
    assert "OCR" in doc["error_message"]


async def test_document_generation_with_verified_references(
    db_app: FastAPI, user_client: AsyncClient
) -> None:
    doc = await upload(db_app, user_client, "biology.pdf", sample_pdf())
    job = await generate(
        db_app,
        user_client,
        source_type="document",
        document_id=doc["id"],
        topic=None,
        mode="auto",
        question_count=5,
        question_types=["single_choice"],
    )
    assert job["status"] == "completed", job
    quiz = (await user_client.get(f"/api/v1/quizzes/{job['quiz_id']}")).json()
    assert quiz["source_type"] == "document"
    assert quiz["source_document"]["available"] is True
    refs = [q["source_reference"] for q in quiz["questions"]]
    assert all(r is not None for r in refs)
    assert any(r["status"] == "verified" and r["page"] in (1, 2) for r in refs)

    # Deleting the source keeps the quiz but marks the source unavailable.
    assert (await user_client.delete(f"/api/v1/documents/{doc['id']}")).status_code == 204
    assert (await user_client.get(f"/api/v1/documents/{doc['id']}")).status_code == 404
    quiz = (await user_client.get(f"/api/v1/quizzes/{job['quiz_id']}")).json()
    assert quiz["source_document"]["available"] is False
    assert len(quiz["questions"]) == 5


async def test_not_ready_document_cannot_generate(
    db_app: FastAPI, user_client: AsyncClient
) -> None:
    doc = await upload(db_app, user_client, "scan.pdf", make_pdf([[""]]))
    response = await user_client.post(
        "/api/v1/quiz-generations",
        json={
            "source_type": "document",
            "document_id": doc["id"],
            "question_count": 5,
            "question_types": ["single_choice"],
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "document_not_ready"


async def test_documents_are_private(
    db_app: FastAPI, user_client: AsyncClient, other_client: AsyncClient
) -> None:
    doc = await upload(db_app, user_client, "biology.pdf", sample_pdf())
    for response in [
        await other_client.get(f"/api/v1/documents/{doc['id']}"),
        await other_client.get(f"/api/v1/documents/{doc['id']}/preview"),
        await other_client.delete(f"/api/v1/documents/{doc['id']}"),
        await other_client.post(
            "/api/v1/quiz-generations",
            json={
                "source_type": "document",
                "document_id": doc["id"],
                "question_count": 5,
                "question_types": ["single_choice"],
            },
        ),
    ]:
        assert response.status_code == 404
    assert (await other_client.get("/api/v1/documents")).json()["total"] == 0
    assert (await user_client.get(f"/api/v1/documents/{doc['id']}")).status_code == 200
