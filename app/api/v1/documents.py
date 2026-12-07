from fastapi import APIRouter, Depends, Request

from app.core.security import require_role
from app.schemas.documents import DocumentOut

router = APIRouter(tags=["documents"])


@router.get("/documents", response_model=list[DocumentOut])
def list_documents(request: Request, user=Depends(require_role("engineer", "admin"))):
    return request.app.state.documents