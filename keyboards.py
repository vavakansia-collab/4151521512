from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

PUBLISH_BUTTON_TEXT = "📢 Опубликовать объявление"
PRICE_EXCHANGE_TEXT = "Обмен"
PRICE_NEGOTIABLE_TEXT = "Жду предложений"
SUBSCRIPTION_CHECK_CALLBACK = "subscription:check"


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=PUBLISH_BUTTON_TEXT)]],
        resize_keyboard=True,
        selective=True,
    )


def price_choice_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=PRICE_EXCHANGE_TEXT),
                KeyboardButton(text=PRICE_NEGOTIABLE_TEXT),
            ],
            [KeyboardButton(text="Отмена")],
        ],
        resize_keyboard=True,
        selective=True,
    )


def photos_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Готово")],
            [KeyboardButton(text="Отмена")],
        ],
        resize_keyboard=True,
        selective=True,
    )


def confirmation_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="💾 Сохранить",
                    callback_data="ad:save",
                ),
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data="ad:cancel",
                ),
            ]
        ]
    )


def publish_keyboard(ad_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🚀 Отправить на модерацию",
                    callback_data=f"ad:publish:{ad_id}",
                )
            ]
        ]
    )


def moderation_keyboard(ad_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Одобрить",
                    callback_data=f"moderate:approve:{ad_id}",
                ),
                InlineKeyboardButton(
                    text="⛔️ Отклонить",
                    callback_data=f"moderate:reject:{ad_id}",
                ),
            ]
        ]
    )


def subscription_keyboard(link: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Подписаться на канал", url=link)],
            [
                InlineKeyboardButton(
                    text="✅ Проверить подписку",
                    callback_data=SUBSCRIPTION_CHECK_CALLBACK,
                )
            ],
        ]
    )
