"""The Colab connector, with a stand-in for Google's library."""

import json
import sys
import types

import pytest

from arzquote import extract_llm
from evals import colab, run


@pytest.fixture
def fake_colab(monkeypatch, tmp_path):
    prompts = []

    def generate_text(prompt, model_name):
        prompts.append((model_name, prompt))
        return "```json\n" + json.dumps({"intent": "other", "language": "en", "items": []}) + "\n```"

    ai = types.SimpleNamespace(generate_text=generate_text)
    module = types.ModuleType("google.colab")
    module.ai = ai
    monkeypatch.setitem(sys.modules, "google", types.ModuleType("google"))
    monkeypatch.setitem(sys.modules, "google.colab", module)
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    monkeypatch.setattr(extract_llm, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(run, "load", lambda split, business: [
        {"id": "x", "lang": "en", "received": "2027-01-11", "text": "Are you open today?",
         "expect": {"intent": "other", "items": [], "zone": None, "pickup": False, "needed_by": None, "payment": None, "company": None, "tax_id": None}}])
    return prompts


def test_colab_run_is_scored_and_saved(fake_colab, tmp_path):
    assert colab.score("gemini-test", "hard", per_minute=6000) == 0
    model, prompt = fake_colab[0]
    assert model == "google/gemini-test" and "Are you open today?" in prompt and "JSON schema:" in prompt
    saved = json.loads((tmp_path / "dubai-building" / "gemini-test_hard.json").read_text())
    assert saved["reader"] == "gemini-test" and saved["overall"]["whole_message_right"] == 1
