"""Unit tests for OCR parser (S3): mime, part selection, fence strip, parse."""

import pytest

from app.services.ocr.parser import (
    detect_mime_type,
    parse_extraction,
    select_text_part,
)


def test_detect_mime_type_png_webp_jpeg():
    assert detect_mime_type("iVBORw0KGgo...") == "image/png"
    assert detect_mime_type("UklGR...") == "image/webp"
    assert detect_mime_type("/9j/4AAQSkZ...") == "image/jpeg"


def test_select_text_part_prefers_last_non_thought():
    data = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "thought A", "thought": True},
                        {"text": "real answer 1"},
                        {"text": "thought B", "thought": True},
                        {"text": "real answer 2"},
                    ]
                }
            }
        ]
    }
    assert select_text_part(data) == "real answer 2"


def test_select_text_part_falls_back_to_last_when_all_thought():
    data = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "thought A", "thought": True},
                        {"text": "thought B", "thought": True},
                    ]
                }
            }
        ]
    }
    assert select_text_part(data) == "thought B"


def test_select_text_part_returns_none_when_no_text():
    assert select_text_part({"candidates": []}) is None
    assert select_text_part({}) is None


def test_parse_extraction_strips_fences():
    text = '```json\n{"fecha":"2026-03-15","remitente":"X"}\n```'
    assert parse_extraction(text)["fecha"] == "2026-03-15"


def test_parse_extraction_extracts_between_first_and_last_brace():
    assert parse_extraction('intro {"fecha":"2026-03-15"} outro')["fecha"] == "2026-03-15"


def test_parse_extraction_replaces_control_chars():
    text = '{"fecha":"2026-03-15",\n"remitente":"A\tB"}'
    assert parse_extraction(text)["remitente"] == "A B"


def test_parse_extraction_raises_on_malformed():
    with pytest.raises(ValueError):
        parse_extraction("esto no es JSON válido")
