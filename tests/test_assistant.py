import pytest
from pydantic import ValidationError

from app.routers.assistant import Ask
from app.services import assistant


def test_assistant_prompt_is_trimmed_and_required():
    assert Ask(prompt="  Jelaskan integral  ").prompt == "Jelaskan integral"
    with pytest.raises(ValidationError):
        Ask(prompt="   ")


@pytest.mark.asyncio
async def test_assistant_returns_clear_local_fallback_when_unconfigured(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "ai_base_url", "")
    monkeypatch.setattr(settings, "ai_api_key", "")
    answer = await assistant.ask_ai("Bantu belajar")
    assert "AI belum dikonfigurasi" in answer


@pytest.mark.asyncio
async def test_assistant_rejects_provider_response_without_text(monkeypatch):
    from app.config import settings

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "   "}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(settings, "ai_base_url", "https://ai.example/v1")
    monkeypatch.setattr(settings, "ai_api_key", "test-key")
    monkeypatch.setattr(assistant.httpx, "AsyncClient", FakeClient)

    with pytest.raises(ValueError, match="no text answer"):
        await assistant.ask_ai("Bantu belajar")
