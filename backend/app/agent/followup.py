import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from langchain_core.messages import AIMessage

from app.config import settings
from app.memory.store import get_support_ticket
from simulator.db import get_crm_conn

AWAITING_CUSTOMER_ACTION_TOOLS = {
    "send_password_reset": {
        "type": "password_reset",
        "label": "Complete password reset",
        "description": "Simulates the customer completing their password reset in the CRM.",
    },
}

_NEGATION_RE = re.compile(
    r"\b(not|no|never|didn'?t|did not|haven'?t|have not|can'?t|cannot|unable|still|failed|failing|error|broken|didn'?t work|not working|not fixed|not resolved|couldn'?t)\b",
    re.IGNORECASE,
)

_CONFIRMATION_RE = re.compile(
    r"\b("
    r"fixed|resolved|solved|sorted|"
    r"worked|working now|works now|it works|"
    r"back in|got back in|got my account back|logged in|signed in|"
    r"(?:able to|can(?: now)?) (?:log ?in|sign ?in|access)|"
    r"reset (?:my )?password|changed (?:my )?password|"
    r"all good|all set|good to go|"
    r"(?:i'?m|im|i am|we'?re|we are) (?:all )?(?:good|set|fine|done|ok|okay)|"
    r"everything (?:is |looks )?(?:good|fine|working|fixed|resolved)|"
    r"(?:that'?s|thats) (?:all|it)|nothing else"
    r")\b",
    re.IGNORECASE,
)


RESOLVED_MARKER = "[[RESOLVED]]"
_RESOLVED_MARKER_RE = re.compile(r"\s*\[\[RESOLVED\]\]\s*", re.IGNORECASE)


def has_resolved_marker(text: str) -> bool:
    """Return True when Troy's LLM explicitly marked the conversation resolved."""
    return bool(_RESOLVED_MARKER_RE.search(text or ""))


def strip_resolved_marker(text: str) -> str:
    """Remove the internal [[RESOLVED]] marker before displaying text to the user."""
    return _RESOLVED_MARKER_RE.sub("", text or "").rstrip()


def is_customer_confirmation(text: str) -> bool:
    """Return True when the customer clearly confirms their issue is fixed / access restored."""
    cleaned = (text or "").strip()
    if not cleaned:
        return False
    if _NEGATION_RE.search(cleaned):
        return False
    return bool(_CONFIRMATION_RE.search(cleaned))


def pending_customer_action_from_messages(
    messages: list[Any],
    completed_actions: set[str] | None = None,
) -> dict[str, str] | None:
    """Inspect thread messages (zero LLM calls) to detect a pending customer-side action."""
    done = completed_actions or set()
    for msg in reversed(messages):
        if getattr(msg, "type", "") != "tool":
            continue
        name = getattr(msg, "name", "")
        action_meta = AWAITING_CUSTOMER_ACTION_TOOLS.get(name)
        if not action_meta:
            continue
        if action_meta["type"] in done:
            return None
        try:
            payload = json.loads(msg.content) if isinstance(msg.content, str) else {}
        except (ValueError, TypeError):
            payload = {}
        if isinstance(payload, dict) and payload.get("sent") is False:
            continue
        return dict(action_meta)
    return None


def _latest_successful_login_id(user_email: str) -> int:
    clean = user_email.strip().lower()
    if not clean:
        return 0
    try:
        with get_crm_conn() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(MAX(la.id), 0) AS max_id
                FROM login_attempts la
                JOIN users u ON u.id = la.user_id
                WHERE lower(u.email) = ? AND la.success = 1
                """,
                (clean,),
            ).fetchone()
            return int(row["max_id"]) if row else 0
    except Exception:
        return 0


def record_simulated_password_reset(user_email: str) -> dict[str, Any]:
    """Record a completed password reset + successful login in the CRM database."""
    clean = user_email.strip().lower()
    with get_crm_conn() as conn:
        user = conn.execute(
            "SELECT id, email, name FROM users WHERE lower(email) = ?",
            (clean,),
        ).fetchone()
        if not user:
            return {"ok": False, "error": f"No CRM user found for '{clean}'."}
        conn.execute(
            """
            INSERT INTO login_attempts (user_id, ip_address, location, device, success, failure_reason)
            VALUES (?, '192.168.1.42', 'San Francisco, US', 'Web Browser', 1, 'password_reset_completed')
            """,
            (user["id"],),
        )
        conn.execute(
            "UPDATE users SET status = 'active', lock_reason = NULL WHERE id = ? AND status = 'locked'",
            (user["id"],),
        )
    return {
        "ok": True,
        "user_id": user["id"],
        "email": user["email"],
        "name": user["name"],
        "event_type": "password_reset_completed",
    }


@dataclass
class TrackedThread:
    thread_id: str
    user_email: str
    action_type: str = "password_reset"
    baseline_login_id: int = 0
    event_confirmed: bool = False
    completed_actions: set[str] = field(default_factory=set)
    handed_off: bool = False
    auto_resolve_on_silence: bool = False
    timer_task: asyncio.Task | None = None


class FollowupManager:
    """Event-driven CRM state watcher and inactivity follow-up manager (zero LLM tool polling)."""

    def __init__(self) -> None:
        self._tracked: dict[str, TrackedThread] = {}
        self._watcher_task: asyncio.Task | None = None

    def get_tracked(self, thread_id: str) -> TrackedThread | None:
        return self._tracked.get(thread_id)

    def completed_actions_for(self, thread_id: str) -> set[str]:
        tracked = self._tracked.get(thread_id)
        return set(tracked.completed_actions) if tracked else set()

    def is_awaiting_confirmation(self, thread_id: str, messages: list[Any]) -> bool:
        tracked = self._tracked.get(thread_id)
        if tracked and (tracked.event_confirmed or tracked.action_type):
            return True
        return pending_customer_action_from_messages(messages) is not None

    def start_watcher(
        self,
        graph_getter: Callable[[], Any],
        on_update: Callable[[str, str], Awaitable[None]],
    ) -> None:
        if not settings.enable_followup_watcher or self._watcher_task is not None:
            return
        self._watcher_task = asyncio.create_task(self._watch_crm_loop(graph_getter, on_update))

    async def shutdown(self) -> None:
        if self._watcher_task:
            self._watcher_task.cancel()
            try:
                await self._watcher_task
            except asyncio.CancelledError:
                pass
            self._watcher_task = None
        for tracked in list(self._tracked.values()):
            self._cancel_timer(tracked)
        self._tracked.clear()

    def _cancel_timer(self, tracked: TrackedThread) -> None:
        if tracked.timer_task and not tracked.timer_task.done():
            tracked.timer_task.cancel()
        tracked.timer_task = None

    def cancel_timer(self, thread_id: str) -> None:
        tracked = self._tracked.get(thread_id)
        if tracked:
            self._cancel_timer(tracked)

    def stop_tracking(self, thread_id: str) -> None:
        tracked = self._tracked.pop(thread_id, None)
        if tracked:
            self._cancel_timer(tracked)

    def track_thread(
        self,
        thread_id: str,
        user_email: str,
        action_type: str,
        graph: Any,
        on_update: Callable[..., Awaitable[None]],
        *,
        auto_resolve_on_silence: bool = False,
    ) -> None:
        existing = self._tracked.get(thread_id)
        if existing:
            self._cancel_timer(existing)
            existing.user_email = user_email or existing.user_email
            existing.action_type = action_type
            existing.handed_off = False
            if auto_resolve_on_silence:
                existing.auto_resolve_on_silence = True
            tracked = existing
        else:
            tracked = TrackedThread(
                thread_id=thread_id,
                user_email=user_email,
                action_type=action_type,
                baseline_login_id=_latest_successful_login_id(user_email),
                auto_resolve_on_silence=auto_resolve_on_silence,
            )
            self._tracked[thread_id] = tracked

        if settings.enable_followup_watcher and settings.followup_checkin_seconds > 0:
            tracked.timer_task = asyncio.create_task(
                self._run_inactivity_flow(thread_id, graph, on_update)
            )

    async def handle_crm_event(
        self,
        thread_id: str,
        user_email: str,
        event_type: str,
        graph: Any,
        on_update: Callable[[str, str], Awaitable[None]],
    ) -> dict[str, Any]:
        """Inject a CRM event directly into the thread without any LLM tool calls."""
        tracked = self._tracked.get(thread_id)
        if not tracked:
            tracked = TrackedThread(
                thread_id=thread_id,
                user_email=user_email,
                action_type="password_reset",
            )
            self._tracked[thread_id] = tracked

        self._cancel_timer(tracked)
        tracked.event_confirmed = True
        tracked.auto_resolve_on_silence = True
        tracked.handed_off = False
        if event_type == "password_reset_completed":
            tracked.completed_actions.add("password_reset")
        tracked.baseline_login_id = _latest_successful_login_id(tracked.user_email)

        config = {"configurable": {"thread_id": thread_id}}
        msg = (
            "I just got an update from our system that your password reset has been completed. "
            "Were you able to sign back into your account? Let me know and I'll close this ticket for you."
        )
        await graph.aupdate_state(config, {"messages": [AIMessage(content=msg)]})
        await on_update(thread_id, msg)

        if settings.enable_followup_watcher and settings.followup_checkin_seconds > 0:
            tracked.timer_task = asyncio.create_task(
                self._run_inactivity_flow(thread_id, graph, on_update)
            )
        return {"ok": True, "thread_id": thread_id, "event_type": event_type, "message": msg}

    async def _watch_crm_loop(
        self,
        graph_getter: Callable[[], Any],
        on_update: Callable[[str, str], Awaitable[None]],
    ) -> None:
        while True:
            await asyncio.sleep(2.0)
            for thread_id, tracked in list(self._tracked.items()):
                if tracked.event_confirmed or not tracked.user_email:
                    continue
                ticket = get_support_ticket(thread_id)
                if not ticket or ticket.get("status") in ("resolved", "closed", "awaiting_approval", "troy_thinking"):
                    continue
                latest_id = _latest_successful_login_id(tracked.user_email)
                if latest_id > tracked.baseline_login_id:
                    try:
                        await self.handle_crm_event(
                            thread_id=thread_id,
                            user_email=tracked.user_email,
                            event_type="password_reset_completed",
                            graph=graph_getter(),
                            on_update=on_update,
                        )
                    except Exception:
                        pass

    async def _run_inactivity_flow(
        self,
        thread_id: str,
        graph: Any,
        on_update: Callable[[str, str], Awaitable[None]],
    ) -> None:
        try:
            await asyncio.sleep(settings.followup_checkin_seconds)
            ticket = get_support_ticket(thread_id)
            if not ticket or ticket.get("status") in ("resolved", "closed", "awaiting_approval", "troy_thinking"):
                return

            config = {"configurable": {"thread_id": thread_id}}
            checkin_msg = "Are you still there? Just checking in to see if your issue is fixed."
            await graph.aupdate_state(config, {"messages": [AIMessage(content=checkin_msg)]})
            await on_update(thread_id, checkin_msg)

            await asyncio.sleep(settings.followup_escalate_seconds)
            ticket = get_support_ticket(thread_id)
            if not ticket or ticket.get("status") in ("resolved", "closed", "awaiting_approval", "troy_thinking"):
                return

            tracked = self._tracked.get(thread_id)
            if tracked and tracked.auto_resolve_on_silence:
                resolve_msg = (
                    "Since the fix has already been applied and I haven't heard back, I'm marking this ticket "
                    "as resolved. Feel free to open a new ticket anytime if you need further help."
                )
                await graph.aupdate_state(config, {"messages": [AIMessage(content=resolve_msg)]})
                self._tracked.pop(thread_id, None)
                try:
                    await on_update(thread_id, resolve_msg, True)
                except TypeError:
                    await on_update(thread_id, resolve_msg)
                return

            handoff_msg = (
                "Since I haven't heard back yet, I've kept this ticket marked active so a human support specialist "
                "can look into it for you. If you're back in and everything is resolved, just reply here to confirm "
                "and I'll automatically close the ticket."
            )
            await graph.aupdate_state(config, {"messages": [AIMessage(content=handoff_msg)]})
            if tracked:
                tracked.handed_off = True
            await on_update(thread_id, handoff_msg)
        except asyncio.CancelledError:
            return


followup_manager = FollowupManager()
