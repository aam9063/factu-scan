"""OCR scan endpoint (S3)."""

import httpx
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.errors import BadRequestError
from app.models.user import User
from app.schemas.scan import ScanRequest, ScanResponse
from app.services.ocr.gemini_client import GeminiClient
from app.services.ocr.service import OcrService

router = APIRouter(prefix="/scan", tags=["scan"])


def get_ocr_service() -> OcrService:
    settings = get_settings()
    return OcrService(GeminiClient(settings.gemini_api_key, httpx.Client()))


@router.post("", response_model=ScanResponse)
def scan(
    payload: ScanRequest,
    _: User = Depends(get_current_user),
    service: OcrService = Depends(get_ocr_service),
) -> ScanResponse:
    if not payload.image:
        raise BadRequestError("Se requiere 'image' en base64")

    data, confianza = service.scan(payload.image)
    return ScanResponse(data=data, confianza=confianza)
