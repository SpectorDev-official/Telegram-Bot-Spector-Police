"""Automated unit & regression tests verifying all reported bug fixes and modular architecture."""

from __future__ import annotations

import asyncio
import datetime
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiogram.enums import ChatMemberStatus, ContentType

from app.config import Settings
from app.db.pool import validate_column, validate_slot
from app.db.repositories import automation as auto_repo
from app.handlers import group_guard, group_mode_fsm, group_mode_toggles, member_events, panel_nav
from app.runtime import runtime
from app.services import lock_engine, scheduler_runner
from app.utils.panel_helpers import cancel_panel_timer, reset_panel_timer
from app.utils.time_utils import format_time_limit, parse_and_normalize_hhmm
from bot import create_dispatcher


def make_settings() -> Settings:
    return Settings(
        bot_token="123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
        sudo_users=(100001,),
        db_host="127.0.0.1",
        db_port=3306,
        db_name="spector_police_db",
        db_user="spector_police",
        db_pass="dummy",
    )


class TimeUtilsTests(unittest.TestCase):
    def test_format_time_limit_composite(self) -> None:
        self.assertEqual(format_time_limit(86400), "1 روز")
        self.assertEqual(format_time_limit(90000), "1 روز و 1 ساعت")
        self.assertEqual(format_time_limit(3660), "1 ساعت و 1 دقیقه")
        self.assertEqual(format_time_limit(300), "5 دقیقه")

    def test_parse_and_normalize_hhmm_zero_pads_and_rejects_nontext(self) -> None:
        self.assertEqual(parse_and_normalize_hhmm("8:5"), "08:05")
        self.assertEqual(parse_and_normalize_hhmm("8:05"), "08:05")
        self.assertEqual(parse_and_normalize_hhmm(" 23:59 "), "23:59")
        self.assertIsNone(parse_and_normalize_hhmm(None))
        self.assertIsNone(parse_and_normalize_hhmm("25:99"))


class DbValidationTests(unittest.IsolatedAsyncioTestCase):
    def test_validate_slot_and_column(self) -> None:
        self.assertEqual(validate_slot(1), 1)
        self.assertEqual(validate_slot("5"), 5)
        with self.assertRaises(ValueError):
            validate_slot(6)
        self.assertEqual(validate_column("is_enabled", frozenset({"is_enabled"})), "is_enabled")
        with self.assertRaises(ValueError):
            validate_column("bad;sql")

    async def test_update_last_run_with_int_slot_no_attribute_error(self) -> None:
        executed: list[tuple[str, tuple]] = []

        class FakeCursor:
            async def execute(self, sql, params):
                executed.append((sql, params))

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

        class FakeConn:
            def cursor(self, *args, **kwargs):
                return FakeCursor()

        class FakeAcquire:
            async def __aenter__(self):
                return FakeConn()

            async def __aexit__(self, *args):
                pass

        today = datetime.date(2026, 12, 2)
        with patch.object(auto_repo, "acquire_conn", return_value=FakeAcquire()):
            await auto_repo.update_post_last_run(-1001, 2, today)
            await auto_repo.update_cleanup_last_run(-1001, 1, today)

        self.assertIn("last_run_2", executed[0][0])
        self.assertIn("last_run_1", executed[1][0])


class PurgeAndSchedulerTests(unittest.IsolatedAsyncioTestCase):
    async def test_purge_messages_natively_handles_ids_under_100(self) -> None:
        deleted_chunks: list[list[int]] = []
        fake_bot = SimpleNamespace(
            send_message=AsyncMock(return_value=SimpleNamespace(message_id=12)),
            delete_messages=AsyncMock(side_effect=lambda chat_id, message_ids: deleted_chunks.append(message_ids)),
        )
        with patch("app.services.lock_engine.asyncio.sleep", new=AsyncMock()):
            dur = await lock_engine.purge_messages_natively(fake_bot, -100123)

        self.assertIsNotNone(dur)
        self.assertEqual(deleted_chunks, [list(range(12, 0, -1))])

    async def test_panel_auto_close_clears_orphaned_fsm_state(self) -> None:
        settings = make_settings()
        bot, _, storage = create_dispatcher(settings)
        from aiogram.fsm.storage.base import StorageKey

        with patch("app.utils.panel_helpers.add_or_update_panel_timer", new=AsyncMock()), \
             patch.object(scheduler_runner, "get_expired_panels", new=AsyncMock(return_value=[(-1001, 55)])), \
             patch.object(bot, "edit_message_text", new=AsyncMock()), \
             patch("app.utils.panel_helpers.remove_panel_timer", new=AsyncMock()), \
             patch("app.services.scheduler_runner.asyncio.sleep", side_effect=[asyncio.CancelledError()]):
            await reset_panel_timer(-1001, 55, owner_id=999, seconds=60)
            key = StorageKey(bot_id=bot.id, chat_id=-1001, user_id=999)
            await storage.set_state(key, "AutoLockForm:waiting_for_time")
            await storage.set_data(key, {"panel_message_id": 55, "owner_id": 999})
            try:
                await scheduler_runner.check_and_close_panels(bot, storage, settings)
            except asyncio.CancelledError:
                pass

        self.assertIsNone(await storage.get_state(key))
        await bot.session.close()


class ModerationPipelineAndBugfixTests(unittest.IsolatedAsyncioTestCase):
    async def test_fsm_nontext_does_not_crash(self) -> None:
        bot = SimpleNamespace(edit_message_text=AsyncMock())
        state = SimpleNamespace(
            get_data=AsyncMock(return_value={"owner_id": 77, "panel_message_id": 88, "time_type": "lock_time"}),
            clear=AsyncMock(),
        )
        msg = SimpleNamespace(
            chat=SimpleNamespace(id=-1005),
            from_user=SimpleNamespace(id=77),
            text=None,
            delete=AsyncMock(),
        )
        await group_mode_fsm.process_lock_time(msg, state, bot)
        state.clear.assert_not_awaited()
        bot.edit_message_text.assert_awaited()

    async def test_noop_answers_cleanly_and_no_gm_stubs(self) -> None:
        cb = SimpleNamespace(answer=AsyncMock())
        await panel_nav.handle_noop(cb)
        cb.answer.assert_awaited_once()

        for action in ("strict_mode", "check_members", "welcome", "spam", "flood"):
            cb_gm = SimpleNamespace(
                from_user=SimpleNamespace(id=100001),
                message=SimpleNamespace(chat=SimpleNamespace(id=-1001), message_id=10, edit_text=AsyncMock()),
                data=f"gm:{action}:100001",
                answer=AsyncMock(),
            )
            with patch("app.utils.permissions.is_group_registered", new=AsyncMock(return_value=True)), \
                 patch.object(group_mode_toggles, "reset_panel_timer", new=AsyncMock()), \
                 patch("app.keyboards.panel.get_deletion_settings", new=AsyncMock(return_value={"auto_delete_bot_msgs": False, "bot_msgs_delete_delay": 60, "delete_service_msgs": False, "mute_spam_notifications": False})), \
                 patch("app.keyboards.panel.get_spam_settings", new=AsyncMock(return_value={"is_enabled": False, "max_violations": 4, "punishment_action": 0})), \
                 patch("app.keyboards.group_mode.get_strict_mode_settings", new=AsyncMock(return_value={"is_enabled": False, "punishment_action": 0, "mute_duration_seconds": 3600, "auto_delete_notification": False, "notification_delete_delay": 60})), \
                 patch("app.keyboards.group_mode.get_member_verification_settings", new=AsyncMock(return_value={"is_enabled": False, "verification_mode": 0, "captcha_delete_delay": 120})), \
                 patch("app.keyboards.group_mode.get_welcome_settings", new=AsyncMock(return_value={"is_enabled": False, "message_mode": 0, "custom_message": None, "auto_delete": False, "delete_delay_seconds": 60})), \
                 patch("app.keyboards.group_mode.get_flood_settings", new=AsyncMock(return_value={"is_enabled": False, "max_messages": 5, "time_window_seconds": 5, "punishment_action": 0})):
                await group_mode_toggles.handle_group_mode_callbacks(cb_gm)
            ans_text = (cb_gm.answer.call_args.args[0] if cb_gm.answer.call_args and cb_gm.answer.call_args.args else "") or ""
            self.assertNotIn("در حال ساخت است", ans_text)

    async def test_reply_with_link_and_swear_still_hits_forced_join_and_locks(self) -> None:
        settings = make_settings()
        bot = SimpleNamespace(
            get_chat_member=AsyncMock(return_value=SimpleNamespace(status=ChatMemberStatus.MEMBER)),
        )
        state = SimpleNamespace(get_state=AsyncMock(return_value=None))
        msg = SimpleNamespace(
            chat=SimpleNamespace(id=-10077, type="supergroup"),
            content_type=ContentType.TEXT,
            from_user=SimpleNamespace(id=12345, full_name="BadUser", mention_html=lambda: "<b>BadUser</b>"),
            sender_chat=None,
            reply_to_message=SimpleNamespace(sender_chat=None),
            is_automatic_forward=False,
            via_bot=None,
            entities=[SimpleNamespace(type="url", offset=0, length=18, url=None)],
            caption_entities=None,
            text="https://evil.test #tag",
            caption=None,
            sticker=None,
            delete=AsyncMock(),
            answer=AsyncMock(return_value=SimpleNamespace(message_id=999)),
        )
        runtime.recently_notified.clear()
        with patch.object(group_guard, "is_group_registered", new=AsyncMock(return_value=True)), \
             patch.object(group_guard, "get_flood_settings", new=AsyncMock(return_value={"is_enabled": False})), \
             patch.object(group_guard, "get_limit_settings", new=AsyncMock(return_value={"is_enabled": False})), \
             patch.object(group_guard, "get_forced_join_settings", new=AsyncMock(return_value={"is_enabled": False, "target_channel_id": None})), \
             patch.object(group_guard, "get_forced_add_settings", new=AsyncMock(return_value={"is_enabled": False})), \
             patch.object(group_guard, "get_auto_lock_settings", new=AsyncMock(return_value={"is_locked": False})), \
             patch.object(group_guard, "get_anti_theft_settings", new=AsyncMock(return_value={"is_enabled": False})), \
             patch.object(group_guard, "get_temp_media_settings", new=AsyncMock(return_value={})), \
             patch("app.services.lock_engine.is_group_registered", new=AsyncMock(return_value=True)), \
             patch("app.services.lock_engine.get_group_locks", new=AsyncMock(return_value={"reply": 0, "link": 1})), \
             patch("app.services.lock_engine.get_deletion_settings", new=AsyncMock(return_value={"auto_delete_bot_msgs": False, "mute_spam_notifications": True})), \
             patch("app.services.lock_engine.get_spam_settings", new=AsyncMock(return_value={"is_enabled": False})), \
             patch("app.services.lock_engine.get_strict_mode_settings", new=AsyncMock(return_value={"is_enabled": False})), \
             patch("app.services.lock_engine.increment_spam_violation", new=AsyncMock(side_effect=[(0, 1), (1, 2)])):
            # First offense on reply+link should delete AND send notice
            await group_guard.handle_group_message(msg, state, bot, settings)
            self.assertEqual(msg.delete.call_count, 1)
            self.assertEqual(msg.answer.call_count, 1)
            # Simulate forced_join adding a different key & make sure second user lock still works (no KeyError!)
            runtime.mark_notified(-10077, 11111, "forced_join", 500, ttl_seconds=10)
            msg2 = SimpleNamespace(**{**msg.__dict__, "from_user": SimpleNamespace(id=22222, full_name="U2", mention_html=lambda: "<b>U2</b>"), "delete": AsyncMock(), "answer": AsyncMock(return_value=SimpleNamespace(message_id=1000))})
            await group_guard.handle_group_message(msg2, state, bot, settings)
            self.assertEqual(msg2.delete.call_count, 1)

    async def test_anti_betrayal_mode_absolute_uses_threshold_1_and_html_bold(self) -> None:
        settings = make_settings()
        bot = SimpleNamespace(
            id=9000000001,
            get_chat_member=AsyncMock(return_value=SimpleNamespace(status=ChatMemberStatus.ADMINISTRATOR)),
            promote_chat_member=AsyncMock(),
            send_message=AsyncMock(),
        )
        event = SimpleNamespace(
            chat=SimpleNamespace(id=-10066),
            from_user=SimpleNamespace(id=555, full_name="RogueAdmin"),
            old_chat_member=SimpleNamespace(status=ChatMemberStatus.MEMBER),
            new_chat_member=SimpleNamespace(status=ChatMemberStatus.KICKED, user=SimpleNamespace(id=444)),
        )
        runtime.admin_ban_tracker.clear()
        with patch.object(member_events, "is_group_registered", new=AsyncMock(return_value=True)), \
             patch.object(member_events, "get_anti_betrayal_settings", new=AsyncMock(return_value={"is_enabled": True, "mode": 1, "timeframe_minutes": 2, "sensitivity": 8})):
            await member_events.on_chat_member_update(event, bot, settings)
        bot.promote_chat_member.assert_awaited_once()
        sent_text = bot.send_message.call_args.args[1]
        self.assertIn("<b>اخطار ضد خیانت</b>", sent_text)
        self.assertNotIn("**", sent_text)

    async def test_auto_post_scheduler_no_false_error_on_success(self) -> None:
        settings = make_settings()
        bot = SimpleNamespace(
            copy_message=AsyncMock(),
            send_message=AsyncMock(),
        )
        now_hm = "22:45"
        with patch("app.services.scheduler_runner.now_in_tz", return_value=datetime.datetime(2026, 12, 2, 22, 45)), \
             patch.object(
                 scheduler_runner,
                 "get_all_active_post_schedules",
                 new=AsyncMock(return_value=[{"group_id": -1001, "time": now_hm, "post_ref": "-1001:55", "schedule_num": 2, "last_run": None}]),
             ), \
             patch.object(scheduler_runner, "update_post_last_run", new=AsyncMock()) as upd_mock, \
             patch("app.services.scheduler_runner.asyncio.sleep", side_effect=[asyncio.CancelledError()]):
            try:
                await scheduler_runner.auto_post_scheduler(bot, settings)
            except asyncio.CancelledError:
                pass
        bot.copy_message.assert_awaited_once()
        upd_mock.assert_awaited_once()
        bot.send_message.assert_not_awaited()

    async def test_forced_add_respects_new_vs_all_mode(self) -> None:
        bot = SimpleNamespace(
            get_chat_member=AsyncMock(return_value=SimpleNamespace(status=ChatMemberStatus.MEMBER)),
        )
        msg = SimpleNamespace(
            chat=SimpleNamespace(id=-10099),
            from_user=SimpleNamespace(id=321, mention_html=lambda: "<b>U</b>"),
            delete=AsyncMock(),
            answer=AsyncMock(return_value=SimpleNamespace(message_id=77)),
        )
        # Mode 0 ("جدید"): existing (non-new) member is NOT blocked
        with patch.object(group_guard, "get_forced_add_settings", new=AsyncMock(return_value={"is_enabled": True, "target_users_mode": 0, "add_count": 3, "message_mode": 0, "custom_message": None, "delete_delay_seconds": 30})), \
             patch.object(group_guard, "is_new_group_member", new=AsyncMock(return_value=False)):
            self.assertFalse(await group_guard._check_forced_add(msg, bot))

        # Mode 1 ("همه"): same non-new member IS blocked when add_count not met
        runtime.recently_notified.clear()
        with patch.object(group_guard, "get_forced_add_settings", new=AsyncMock(return_value={"is_enabled": True, "target_users_mode": 1, "add_count": 3, "message_mode": 0, "custom_message": None, "delete_delay_seconds": 30})), \
             patch.object(group_guard, "get_user_add_count", new=AsyncMock(return_value=0)):
            self.assertTrue(await group_guard._check_forced_add(msg, bot))
            self.assertEqual(msg.delete.call_count, 1)


if __name__ == "__main__":
    unittest.main()
