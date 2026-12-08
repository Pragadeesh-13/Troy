from types import SimpleNamespace

from app.agent import suggestions
from app.config import settings


def test_rejects_agent_questions_and_preserves_customer_replies():
    result = suggestions.parse_suggestions_json('''{"suggestions": [
        "Can you tell me if the app crashes?",
        "Please share the error message",
        "The app keeps crashing",
        "It's running slowly",
        "Both are happening"
    ]}''')
    assert result == ["The app keeps crashing", "It's running slowly", "Both are happening"]


async def test_uses_conversation_model_and_handles_agent_only_output(monkeypatch):
    seen = {}

    class FakeLLM:
        def __init__(self, **kwargs):
            seen.update(kwargs)

        async def ainvoke(self, messages):
            seen["prompt"] = messages[0].content
            return SimpleNamespace(content='{"suggestions": ["What error do you see?"]}')

    monkeypatch.setattr(suggestions, "ChatOpenAI", FakeLLM)
    result = await suggestions.generate_quick_replies("The app crashes", "What error message appears?")
    assert seen["base_url"] == settings.llm_base_url
    assert seen["model"] == settings.llm_model
    assert "CUSTOMER REPLIES" in seen["prompt"]
    assert result and all("?" not in reply for reply in result)
