import logging

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile

from app.core.security import require_role
from app.ingestion.service import MAX_BYTES, IngestError, build_catalog, index_version, ingest_pdf
from app.schemas.documents import DocumentListOut, IngestOut

router = APIRouter(tags=["documents"])
log = logging.getLogger("knowledge")


@router.get("/documents", response_model=DocumentListOut)
def list_documents(request: Request, user=Depends(require_role("engineer", "admin"))):
    return {"items": request.app.state.documents}


@router.post("/documents", response_model=IngestOut)
def upload_document(request: Request, response: Response, file: UploadFile = File(...),
                    user=Depends(require_role("admin"))):
    # Uploaded text is DATA: it is indexed and quoted, never executed or followed as instructions.
    s = request.app.state
    data = file.file.read(MAX_BYTES + 1)
    try:
        result = ingest_pdf(s.retriever, data, file.filename, s.docs_dir, s.chunks_path)
    except IngestError as e:
        raise HTTPException(status_code=422, detail=str(e))
    s.documents = build_catalog(s.retriever.chunks)
    s.index_version = index_version(s.chunks_path)
    response.status_code = 200 if result["replaced"] else 201     # re-upload is a safe retry
    log.info("document ingested by=%s %s", user.get("sub"), result)
    return result
