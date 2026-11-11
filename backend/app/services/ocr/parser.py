"""Pure OCR response parsing (S3) — no framework or DB imports.

Ported 1:1 from the Edge Function: MIME detection, part selection, markdown
fence stripping + JSON extraction, and ``confianza`` derivation.
"""

import json
import re


def detect_mime_type(base64_image: str) -> str:
    if base64_image.startswith("iVBOR"):
        return "image/png"
    if base64_image.startswith("UklGR"):
        return "image/webp"
    return "image/jpeg"


def select_text_part(gemini_data: dict) -> str | None:
    """Collect all text parts; prefer the last non-"thought" part, else last."""
    parts: list[dict] = []
    for candidate in gemini_data.get("candidates") or []:
        for part in candidate.get("content", {}).get("parts") or []:
            if isinstance(part.get("text"), str):
                parts.append(part)

    if not parts:
        return None

    non_thought = [p for p in parts if not p.get("thought")]
    if non_thought:
        return non_thought[-1]["text"]
    return parts[-1]["text"]


def _clean_text(text: str) -> str:
    clean = re.sub(r"```json\s*", "", text)
    clean = re.sub(r"```\s*", "", clean).strip()

    start = clean.find("{")
    end = clean.rfind("}")
    if start >= 0 and end > start:
        clean = clean[start : end + 1]

    return re.sub(r"[\r\n\t]", " ", clean)


def parse_extraction(text: str) -> dict:
    return json.loads(_clean_text(text))


def derive_confianza(extracted: dict) -> str:
    """Count non-null/non-empty of fecha/remitente/destinatario/mercancia.

    ``expedicion`` is deliberately NOT counted.
    """
    filled = sum(
        1
        for field in ("fecha", "remitente", "destinatario", "mercancia")
        if extracted.get(field) is not None and extracted.get(field) != ""
    )
    if filled <= 2:
        return "baja"
    if filled == 3:
        return "media"
    return "alta"
