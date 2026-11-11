"""Unit tests for OCR service error mapping (S3) — no network (MockTransport)."""

import json
import pathlib

import httpx
import pytest

from app.core.errors import OcrParseError, OcrTimeoutError, OcrUpstreamError
from app.services.ocr.gemini_client import GeminiClient
from app.services.ocr.service import OcrService

FIXTURES = pathlib.Path(__file__).parent.parent / "fixtures" / "gemini_responses"


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _service(handler) -> OcrService:
    client = GeminiClient("key", httpx.Client(transport=httpx.MockTransport(handler)))
    return OcrService(client)


def test_upstream_error_maps_to_502():
    def handler(request):
        return httpx.Response(502, text="bad gateway")

    with pytest.raises(OcrUpstreamError):
        _service(handler).scan("iVBORbase64")


def test_timeout_maps_to_504():
    def handler(request):
        raise httpx.TimeoutException("timeout")

    with pytest.raises(OcrTimeoutError):
        _service(handler).scan("iVBORbase64")


def test_no_text_parts_maps_to_parse_error():
    def handler(request):
        return httpx.Response(200, json={"candidates": []})

    with pytest.raises(OcrParseError):
        _service(handler).scan("iVBORbase64")


def test_thought_only_maps_to_parse_error():
    def handler(request):
        return httpx.Response(200, json=_load("thought_only.json"))

    with pytest.raises(OcrParseError):
        _service(handler).scan("iVBORbase64")


def test_malformed_json_maps_to_parse_error():
    def handler(request):
        return httpx.Response(200, json=_load("malformed.json"))

    with pytest.raises(OcrParseError):
        _service(handler).scan("iVBORbase64")


def test_fenced_json_parses():
    def handler(request):
        return httpx.Response(200, json=_load("fenced.json"))

    data, confianza = _service(handler).scan("iVBORbase64")
    assert data["fecha"] == "2026-03-15"
    assert confianza == "alta"


def test_success_normalizes_bultos_and_expedicion():
    def handler(request):
        return httpx.Response(200, json=_load("valid.json"))

    data, confianza = _service(handler).scan("iVBORbase64")
    assert data["bultos"] == 2
    assert data["expedicion"] == "EXP-123"
    assert confianza == "alta"
