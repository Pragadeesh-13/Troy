import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import settings

SUGGESTIONS_SYSTEM_PROMPT = (
    "You are generating 3 short, natural follow-up quick-reply buttons for a customer chatting with Troy (CRM Support).\n"
    "Based on the customer's issue and Troy's latest reply, suggest 3 concise next things the customer might click to say "
    "(each 3 to 7 words, written in first person from the customer's perspective).\n"
    'Return ONLY JSON: {"suggestions": ["...", "...", "..."]}'
)

SUGGESTIONS_SCHEMA: dict[str, Any] = {
    "type": "json_schema",
    "json_schema": {
        "name": "quick_replies",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "suggestions": {
                    "type": "array",
                    "items": {"type": "string"},
                }
            },
            "required": ["suggestions"],
            "additionalProperties": False,
        },
    },
}


def parse_suggestions_json(raw_text: str) -> list[str]:
    """Extract up to 4 clean short quick-reply strings from JSON output."""
    if not raw_text:
        return []
    cleaned = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        return []
    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError:
        return []
    items = parsed.get("suggestions") if isinstance(parsed, dict) else None
    if not isinstance(items, list):
        return []
    out: list[str] = []
    for item in items:
        text = str(item).strip()
        if text and text not in out:
            out.append(text[:80])
        if len(out) >= 4:
            break
    return out


async def generate_quick_replies(user_message: str, assistant_reply: str) -> list[str]:
    """Generate contextual quick-reply bubbles for the customer based on the latest turn."""
    if not assistant_reply.strip():
        return []
    base_url = settings.classifier_base_url.strip() or settings.llm_base_url
    try:
        llm = ChatOpenAI(
            base_url=base_url,
            model=settings.classifier_model,
            api_key=settings.llm_api_key,
            temperature=0.2,
            max_tokens=120,
            timeout=15.0,
            extra_body={
                "chat_template_kwargs": {"enable_thinking": False},
                "response_format": SUGGESTIONS_SCHEMA,
            },
        )
        prompt = f"Customer: {user_message.strip()[:300]}\nTroy: {assistant_reply.strip()[:600]}"
        res: Any = await llm.ainvoke(
            [
                SystemMessage(content=SUGGESTIONS_SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
        )
        return parse_suggestions_json(str(getattr(res, "content", "")))
    except Exception:
        return []
