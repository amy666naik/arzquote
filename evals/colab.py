"""Score a Gemini model inside Google Colab, with no API key.

Colab gives every user a few Gemini models through its google.colab.ai library. From the project folder, in a cell:

    from evals.colab import score
    score("gemini-3.5-flash-lite", "test")

Only the connection differs from a normal run. The prompt, the parsing, the checks and the scoring are the project's
own. That library takes a prompt and nothing else, so the JSON format is described in the prompt, not enforced.
"""

from __future__ import annotations

import json

import httpx

from arzquote.business import DEFAULT
from arzquote.extract_llm import Settings

from . import run


def _answer(request: httpx.Request) -> httpx.Response:
    """Play the part of an OpenAI-compatible endpoint, and pass the prompt on to Colab's Gemini."""
    from google.colab import ai

    body = json.loads(request.content)
    if body["response_format"]["type"] == "json_schema":
        return httpx.Response(400, json={"error": {"message": "This library takes a prompt only"}})
    prompt = "\n\n".join(message["content"] for message in body["messages"])
    try:
        text = ai.generate_text(prompt, model_name=f"google/{body['model']}")
    except Exception as error:  # noqa: BLE001  the library passes on whatever its own client raises
        return httpx.Response(getattr(error, "status_code", None) or 500, json={"error": {"message": str(error)[:200]}})
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def score(model: str, split: str = "test", business: str = DEFAULT, per_minute: int = 10) -> int:
    settings = Settings("http://localhost/colab", "", model, waits=(10, 30, 60))
    with httpx.Client(transport=httpx.MockTransport(_answer)) as client:
        return run.finish(run.run(split, settings, per_minute, client, business))
