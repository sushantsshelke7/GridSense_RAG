from fastapi import APIRouter

from app.api.v1 import ask, documents

router = APIRouter()
router.include_router(ask.router)
router.include_router(documents.router)