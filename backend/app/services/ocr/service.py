"""OCR service — composes the Gemini client with the pure parser (S3)."""

import httpx

from app.core.errors import OcrParseError, OcrTimeoutError, OcrUpstreamError
from app.services.ocr.gemini_client import GeminiClient
from app.services.ocr.parser import (
    derive_confianza,
    detect_mime_type,
    parse_extraction,
    select_text_part,
)
from app.services.ocr.prompt import EXTRACTION_PROMPT

_TEXT_FIELDS = [
    "fecha",
    "remitente",
    "departamento_remitente",
    "destinatario",
    "departamento_destinatario",
    "mercancia",
    "tipo_envio",
    "expedicion",
]


def _normalize(extracted: dict) -> dict:
    """Map raw Gemini fields to the 9-field scan shape (strings ``or None``)."""
    data = {field: (extracted.get(field) or None) for field in _TEXT_FIELDS}

    raw_bultos = extracted.get("bultos")
    if raw_bultos is None or raw_bultos == "":
        data["bultos"] = None
    else:
        try:
            data["bultos"] = int(float(raw_bultos))
        except (TypeError, ValueError):
            data["bultos"] = None

    return data


class OcrService:
    def __init__(self, client: GeminiClient):
        self.client = client

    def scan(self, image_base64: str) -> tuple[dict, str]:
        mime_type = detect_mime_type(image_base64)

        try:
            gemini_data = self.client.generate(EXTRACTION_PROMPT, image_base64, mime_type)
        except httpx.TimeoutException:
            raise OcrTimeoutError("OCR service timed out") from None
        except (httpx.HTTPStatusError, httpx.RequestError):
            raise OcrUpstreamError("Error del servicio OCR") from None

        text = select_text_part(gemini_data)
        if text is None:
            raise OcrParseError("No se pudo extraer información")

        try:
            extracted = parse_extraction(text)
        except ValueError:
            raise OcrParseError("Formato no reconocido") from None

        return _normalize(extracted), derive_confianza(extracted)
