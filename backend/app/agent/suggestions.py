import json
import re
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from app.config import settings
from app.agent.providers import effective_llm_settings, get_vertex_llm, message_text

SUGGESTIONS_SYSTEM_PROMPT = """Write exactly 3 suggested CUSTOMER REPLIES to Troy's latest support message.
You are writing what the customer will say next, NOT what the support agent will ask.
Each button is sent verbatim as a customer message. Use short, natural statements,
3 to 7 words each, in the customer's voice. Answer the latest clarification when possible.
Never ask the customer a question, repeat Troy's questions, offer help as the agent,
or claim an action was performed by support. Do not invent error codes, account details,
or claim the issue is resolved. Offer distinct plausible options the customer can choose.
Examples:
Troy: Is the app crashing or running slowly?
Customer replies: ["The app keeps crashing", "It's running slowly", "Both are happening"]
Troy: What error message appears?
Customer replies: ["I'll share the error message", "There is no error message", "Help me find the error"]
Return ONLY JSON: {"suggestions": ["...", "...", "..."]}
"""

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
                    "minItems": 3,
                    "maxItems": 3,
                    "items": {"type": "string", "maxLength": 80},
                }
            },
            "required": ["suggestions"],
            "additionalProperties": False,
        },
    },
}


def parse_suggestions_json(raw_text: str) -> list[str]:
    """Extract up to 3 customer statements, excluding questions and agent prompts."""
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
        if not isinstance(item, str):
            continue
        text = item.strip()
        agent_prompt = re.match(r"(?i)^(can you|could you|would you|please (provide|tell|share|confirm)|what |which |are you|do you|have you|let me (check|investigate)|i can help)", text)
        if text and len(text) <= 80 and len(text.split()) <= 10 and "?" not in text and not agent_prompt and text.casefold() not in {value.casefold() for value in out}:
            out.append(text)
        if len(out) >= 3:
            break
    return out


async def generate_quick_replies(user_message: str, assistant_reply: str) -> list[str]:
    """Generate contextual quick-reply bubbles for the customer based on the latest turn."""
    if not assistant_reply.strip():
        return []
    cfg = effective_llm_settings()
    base_url = cfg.llm_base_url
    try:
        if cfg.llm_provider == "vertex":
            llm = get_vertex_llm(model=cfg.llm_model, temperature=0.2, max_tokens=1024,
                                  schema=SUGGESTIONS_SCHEMA["json_schema"]["schema"])
        else:
            llm = ChatOpenAI(
                base_url=base_url,
                model=cfg.llm_model,
                api_key=cfg.llm_api_key,
                temperature=0.2,
                max_tokens=180,
                timeout=15.0,
                extra_body={
                    "chat_template_kwargs": {"enable_thinking": False},
                    "response_format": SUGGESTIONS_SCHEMA,
                },
            )
        prompt = f"Customer: {user_message.strip()[:600]}\nTroy: {assistant_reply.strip()[-2000:]}"
        res: Any = await llm.ainvoke(
            [
                SystemMessage(content=SUGGESTIONS_SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
        )
        return parse_suggestions_json(message_text(getattr(res, "content", ""))) or [
            "I can share more details", "Help me find that information", "Let me check and confirm",
        ]
    except Exception:
        return []
