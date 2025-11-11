from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class AdCreationState(StatesGroup):
    waiting_for_photos = State()
    waiting_for_description = State()
    waiting_for_price = State()
    waiting_for_confirmation = State()


class BuyRequestState(StatesGroup):
    waiting_for_text = State()


class AdStatusState(StatesGroup):
    waiting_for_link = State()
