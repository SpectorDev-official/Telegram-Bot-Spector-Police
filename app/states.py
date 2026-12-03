"""FSM state groups and shared state-cleanup helpers."""

from aiogram.fsm.state import State, StatesGroup


class AutoCleanupForm(StatesGroup):
    waiting_for_time = State()


class AutoLockForm(StatesGroup):
    waiting_for_time = State()


class AutoPostForm(StatesGroup):
    waiting_for_time = State()
    waiting_for_message = State()


class ForcedJoinForm(StatesGroup):
    waiting_for_channel = State()
    waiting_for_text = State()


class ForcedAddForm(StatesGroup):
    waiting_for_text = State()


class WelcomeForm(StatesGroup):
    waiting_for_text = State()
