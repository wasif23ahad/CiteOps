from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status

from app.adapters.parser_pymupdf import UnsupportedDocumentFormatError
from app.core.config import is_vercel_runtime
from app.core.rate_limit import enforce_tenant_rate_limit
from app.domain.models import TENANT_ID_PATTERN, DocType
from app.schemas.ingest import IngestResponse
from app.services.ingestion import MAX_UPLOAD_BYTES, IngestionOrchestrator, PayloadTooLargeError

router = APIRouter(tags=["ingestion"])

_VERCEL_MAX_UPLOAD_BYTES = 4 * 1024 * 1024  # Below Vercel Functions' 4.5 MB request body cap


def _get_orchestrator(request: Request) -> IngestionOrchestrator:
    orchestrator: IngestionOrchestrator | None = getattr(
        request.app.state, "ingestion_orchestrator", None
    )
    if orchestrator is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Ingestion service is not initialized (check DB and GEMINI_API_KEY).",
        )
    return orchestrator


@router.post("/ingest", response_model=IngestResponse)
async def ingest_document(
    request: Request,
    file: Annotated[UploadFile, File(description="PDF, Markdown, or plain-text document")],
    tenant_id: Annotated[str, Form(pattern=TENANT_ID_PATTERN, min_length=2, max_length=63)],
    doc_type: Annotated[DocType, Form()],
    version: Annotated[str, Form(min_length=1, max_length=64)],
    doc_title: Annotated[str | None, Form(max_length=200)] = None,
    replace_existing: Annotated[bool, Form()] = True,
) -> IngestResponse:
    """Idempotently ingest a PDF or Markdown file into a tenant's isolated knowledge base."""
    await enforce_tenant_rate_limit(request, tenant_id)
    orchestrator = _get_orchestrator(request)

    max_upload_bytes = _VERCEL_MAX_UPLOAD_BYTES if is_vercel_runtime() else MAX_UPLOAD_BYTES

    # Bounded read prevents OOM-kills on oversized uploads before validation
    file_bytes = await file.read(max_upload_bytes + 1)
    if len(file_bytes) > max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum size of {max_upload_bytes // (1024 * 1024)} MB.",
        )

    # Strip any client-supplied directory components before storing metadata
    safe_filename = Path(file.filename or "uploaded_document.md").name or "uploaded_document.md"

    try:
        return await orchestrator.ingest(
            tenant_id=tenant_id,
            file_bytes=file_bytes,
            filename=safe_filename,
            doc_type=doc_type,
            version=version.strip(),
            doc_title=doc_title,
            replace_existing=replace_existing,
        )
    except PayloadTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc
    except (UnsupportedDocumentFormatError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
