from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

PUBLISH_BUTTON_TEXT = "📢 Опубликовать объявление"
STATUS_BUTTON_TEXT = "📦 Статус объявления"
PRICE_EXCHANGE_TEXT = "Обмен"
PRICE_NEGOTIABLE_TEXT = "Жду предложений"
SUBSCRIPTION_CHECK_CALLBACK = "subscription:check"
AD_TYPE_SELL = "ad:type:sell"
AD_TYPE_BUY = "ad:type:buy"
AD_STATUS_AVAILABLE = "available"
AD_STATUS_SOLD = "sold"
AD_STATUS_ACTIVE = "active"
AD_STATUS_INACTIVE = "inactive"
STATUS_AVAILABLE_LABEL = "В наличии"
STATUS_SOLD_LABEL = "Продано"
STATUS_ACTIVE_LABEL = "Актуально"
STATUS_INACTIVE_LABEL = "Неактуально"


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=PUBLISH_BUTTON_TEXT)],
            [KeyboardButton(text=STATUS_BUTTON_TEXT)],
        ],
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


def ad_type_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🛒 Купить", callback_data=AD_TYPE_BUY),
                InlineKeyboardButton(text="💼 Продать", callback_data=AD_TYPE_SELL),
            ]
        ]
    )


def ad_status_keyboard(
    ad_id: int,
    ad_type: str,
    current_status: str | None,
) -> InlineKeyboardMarkup:
    if ad_type == "buy":
        options = [
            (STATUS_ACTIVE_LABEL, AD_STATUS_ACTIVE),
            (STATUS_INACTIVE_LABEL, AD_STATUS_INACTIVE),
        ]
    else:
        options = [
            (STATUS_AVAILABLE_LABEL, AD_STATUS_AVAILABLE),
            (STATUS_SOLD_LABEL, AD_STATUS_SOLD),
        ]
    row = []
    for label, key in options:
        suffix = " ✅" if current_status == label else ""
        row.append(
            InlineKeyboardButton(
                text=f"{label}{suffix}",
                callback_data=f"adstatus:set:{ad_id}:{key}",
            )
        )
    return InlineKeyboardMarkup(inline_keyboard=[row])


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
