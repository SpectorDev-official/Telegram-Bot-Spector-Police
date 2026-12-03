"""Shared in-memory runtime caches and throttling/FSM trackers."""

from __future__ import annotations

import time
from collections import defaultdict, deque


class RuntimeState:
    """In-memory ephemeral state shared across handlers and schedulers."""

    def __init__(self) -> None:
        self.admin_ban_tracker: dict[int, dict[int, deque[float]]] = defaultdict(
            lambda: defaultdict(deque)
        )
        self.user_message_tracker: dict[int, dict[int, deque[float]]] = defaultdict(
            lambda: defaultdict(deque)
        )
        self.user_flood_tracker: dict[int, dict[int, deque[float]]] = defaultdict(
            lambda: defaultdict(deque)
        )
        self.duplicate_tracker: dict[int, dict[int, tuple[str, float]]] = defaultdict(dict)
        # Stores {chat_id: {user_id: {key: (msg_id, expires_at_ts)}}}
        self.recently_notified: dict[int, dict[int, dict[str, tuple[int, float]]]] = {}
        self.group_creators: dict[int, int] = {}
        # Maps (chat_id, panel_message_id) -> owner_id so auto-close can clear orphaned FSM state
        self.panel_owners: dict[tuple[int, int], int] = {}
        # Pending captcha verification challenges: (chat_id, user_id) -> expected_answer
        self.pending_captchas: dict[tuple[int, int], str] = {}

    def is_notified_recently(
        self, chat_id: int, user_id: int, key: str, now_ts: float | None = None
    ) -> bool:
        entry = self.recently_notified.get(chat_id, {}).get(user_id, {}).get(key)
        if not entry:
            return False
        _, expires_at = entry
        current = now_ts if now_ts is not None else time.time()
        if current >= expires_at:
            self.clear_notified(chat_id, user_id, key)
            return False
        return True

    def mark_notified(
        self,
        chat_id: int,
        user_id: int,
        key: str,
        msg_id: int,
        ttl_seconds: float,
        now_ts: float | None = None,
    ) -> None:
        current = now_ts if now_ts is not None else time.time()
        expires_at = current + max(1.0, ttl_seconds)
        chat_map = self.recently_notified.setdefault(chat_id, {})
        user_map = chat_map.setdefault(user_id, {})
        user_map[key] = (msg_id, expires_at)

    def clear_notified(
        self, chat_id: int, user_id: int, key: str, expected_msg_id: int | None = None
    ) -> None:
        chat_map = self.recently_notified.get(chat_id)
        if not chat_map:
            return
        user_map = chat_map.get(user_id)
        if not user_map or key not in user_map:
            return
        msg_id, _ = user_map[key]
        if expected_msg_id is not None and msg_id != expected_msg_id:
            return
        del user_map[key]
        if not user_map:
            del chat_map[user_id]
        if not chat_map:
            del self.recently_notified[chat_id]


runtime = RuntimeState()
