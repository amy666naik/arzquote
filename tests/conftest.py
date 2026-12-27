import json
from datetime import date

import httpx
import pytest

from arzquote.extract_llm import Settings

MONDAY = date(2027, 1, 11)


@pytest.fixture(autouse=True)
def own_database(tmp_path, monkeypatch):
    """Every test gets an empty log and no real model."""
    monkeypatch.setenv("ARZQUOTE_DB", str(tmp_path / "test.db"))
    for name in ("BUSINESS", "LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY", "ARZQUOTE_API_KEY", "WHATSAPP_APP_SECRET", "WHATSAPP_VERIFY_TOKEN"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def fake_model():
    """A stand-in for an OpenAI-compatible endpoint. Give it the answers it should send back, in order."""
    def build(*answers, status=200):
        queue, seen = list(answers), []

        def handle(request: httpx.Request) -> httpx.Response:
            seen.append(json.loads(request.content))
            answer = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(answer, httpx.Response):
                return answer
            text = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
            return httpx.Response(status, json={"choices": [{"message": {"content": text}}],
                                                "usage": {"prompt_tokens": 900, "completion_tokens": 80}})

        client = httpx.Client(transport=httpx.MockTransport(handle))
        return Settings("https://model.test/v1", "test-key", "fake-model", waits=(0,)), client, seen
    return build
