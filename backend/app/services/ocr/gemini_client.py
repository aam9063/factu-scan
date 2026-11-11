"""Gemini 2.5 Flash client — the ONLY I/O boundary (S3)."""

import httpx

GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-2.5-flash:generateContent"
)


class GeminiClient:
    def __init__(self, api_key: str, client: httpx.Client):
        self.api_key = api_key
        self.client = client

    def generate(
        self,
        prompt: str,
        image_base64: str,
        mime_type: str,
        timeout: float = 30.0,
    ) -> dict:
        response = self.client.post(
            f"{GEMINI_URL}?key={self.api_key}",
            json={
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {"inline_data": {"mime_type": mime_type, "data": image_base64}},
                        ],
                    }
                ],
                "generationConfig": {
                    "temperature": 0.1,
                    "maxOutputTokens": 8192,
                },
            },
            timeout=timeout,
        )
        response.raise_for_status()
        return response.json()
