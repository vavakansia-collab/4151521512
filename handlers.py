from __future__ import annotations

import html
from typing import Sequence

from aiogram import F, Router
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (
    CallbackQuery,
    InputMediaPhoto,
    Message,
    ReplyKeyboardRemove,
)

from config import Settings
from database import Ad, Database
from keyboards import (
    PRICE_EXCHANGE_TEXT,
    PRICE_NEGOTIABLE_TEXT,
    PUBLISH_BUTTON_TEXT,
    SUBSCRIPTION_CHECK_CALLBACK,
    confirmation_keyboard,
    main_menu_keyboard,
    moderation_keyboard,
    photos_keyboard,
    price_choice_keyboard,
    publish_keyboard,
    subscription_keyboard,
)
from states import AdCreationState


def create_router(database: Database, settings: Settings) -> Router:
    router = Router()

    @router.message(CommandStart())
    async def cmd_start(message: Message, state: FSMContext) -> None:
        user = message.from_user
        if user is None:
            return
        await state.clear()
        if not await _ensure_subscription(
            message=message,
            bot=message.bot,
            user_id=user.id,
            settings=settings,
        ):
            return
        await database.add_user(
            user_id=user.id,
            username=user.username,
            full_name=user.full_name,
        )
        text = (
            "Vape Market Pavlovo | 2025\n"
            "dev by @r2dgo"
        )
        await message.answer(text, reply_markup=main_menu_keyboard())

    @router.message(F.text == PUBLISH_BUTTON_TEXT)
    async def start_ad_creation(message: Message, state: FSMContext) -> None:
        user = message.from_user
        if user is None:
            return
        if not await _ensure_subscription(
            message=message,
            bot=message.bot,
            user_id=user.id,
            settings=settings,
        ):
            return

        if await state.get_state():
            await message.answer(
                "Сначала завершите создание текущего объявления или нажмите «Отмена».",
            )
            return

        await state.set_state(AdCreationState.waiting_for_photos)
        await state.update_data(photos=[])
        await message.answer(
            "Загрузи от 1 до 5 фото товара. После загрузки нажми «Готово».",
            reply_markup=photos_keyboard(),
        )

    @router.message(AdCreationState.waiting_for_photos, F.photo)
    async def collect_photos(message: Message, state: FSMContext) -> None:
        data = await state.get_data()
        photos: list[str] = data.get("photos", [])
        if len(photos) >= 5:
            await message.answer("Добавлено максимальное количество фото (5). Нажми «Готово».")
            return
        photos.append(message.photo[-1].file_id)
        await state.update_data(photos=photos)
        await message.answer(f"Фото сохранено ({len(photos)}/5). Загрузи ещё или нажми «Готово».")

    @router.message(AdCreationState.waiting_for_photos, F.text)
    async def finish_photos(message: Message, state: FSMContext) -> None:
        text = (message.text or "").strip().lower()
        if text == "отмена":
            await state.clear()
            await message.answer(
                "Создание объявления отменено.",
                reply_markup=main_menu_keyboard(),
            )
            return
        if text != "готово":
            await message.answer("Отправь фото товара или нажми «Готово», когда закончишь.")
            return
        data = await state.get_data()
        photos: list[str] = data.get("photos", [])
        if not photos:
            await message.answer("Нужно прикрепить хотя бы одно фото.")
            return
        await state.set_state(AdCreationState.waiting_for_description)
        await message.answer(
            "Опиши товар. Можно указать состояние, комплектацию и любые детали.",
            reply_markup=ReplyKeyboardRemove(),
        )

    @router.message(AdCreationState.waiting_for_description, F.text)
    async def receive_description(message: Message, state: FSMContext) -> None:
        text = message.text.strip()
        if len(text) < 10:
            await message.answer("Описание слишком короткое. Добавь больше деталей (минимум 10 символов).")
            return
        await state.update_data(description=text)
        await state.set_state(AdCreationState.waiting_for_price)
        await message.answer(
            "Теперь укажи цену в рублях (только число) или выбери один из вариантов ниже.",
            reply_markup=price_choice_keyboard(),
        )

    @router.message(AdCreationState.waiting_for_description)
    async def description_required(message: Message) -> None:
        await message.answer("Пожалуйста, отправь текстовое описание товара.")

    @router.message(AdCreationState.waiting_for_price, F.text)
    async def receive_price(message: Message, state: FSMContext) -> None:
        text = (message.text or "").strip()
        lowered = text.lower()

        if lowered == "отмена":
            await state.clear()
            await message.answer(
                "Создание объявления отменено.",
                reply_markup=main_menu_keyboard(),
            )
            return

        if text in (PRICE_EXCHANGE_TEXT, PRICE_NEGOTIABLE_TEXT):
            price_value = text
        else:
            digits = text.replace(" ", "")
            if not digits.isdigit():
                await message.answer(
                    "Цена должна быть числом, либо выбери кнопку «Обмен» или «Жду предложений».",
                )
                return
            if digits == "0":
                await message.answer("Цена должна быть больше нуля.")
                return
            price_value = digits

        await state.update_data(price=price_value)
        await state.set_state(AdCreationState.waiting_for_confirmation)
        data = await state.get_data()
        await message.answer(
            "Отлично, вот как будет выглядеть объявление.",
            reply_markup=ReplyKeyboardRemove(),
        )
        caption = _build_caption(
            description=data["description"],
            price=price_value,
        )
        await _send_media_preview(message, data["photos"], caption)
        await message.answer(
            "Проверь данные и нажми «Сохранить», чтобы перейти к публикации.",
            reply_markup=confirmation_keyboard(),
        )

    @router.message(AdCreationState.waiting_for_price)
    async def price_required(message: Message) -> None:
        await message.answer(
            "Укажи цену в рублях числом или используй кнопку «Обмен» / «Жду предложений».",
        )

    @router.callback_query(AdCreationState.waiting_for_confirmation, F.data == "ad:save")
    async def save_ad(callback: CallbackQuery, state: FSMContext) -> None:
        user = callback.from_user
        if user is None:
            return
        data = await state.get_data()
        ad_id = await database.create_ad(
            author_id=user.id,
            description=data["description"],
            price=data["price"],
            photos=data["photos"],
        )
        await state.clear()
        await callback.message.answer(
            f"Объявление №{ad_id} сохранено в черновиках.",
            reply_markup=publish_keyboard(ad_id),
        )
        await callback.message.answer(
            "Кнопка публикации всегда доступна под строкой ввода.",
            reply_markup=main_menu_keyboard(),
        )
        await callback.answer("Черновик сохранён.")

    @router.callback_query(
        AdCreationState.waiting_for_confirmation, F.data == "ad:cancel"
    )
    async def cancel_creation(callback: CallbackQuery, state: FSMContext) -> None:
        await state.clear()
        await callback.message.answer(
            "Создание объявления отменено.",
            reply_markup=main_menu_keyboard(),
        )
        await callback.answer()

    @router.callback_query(F.data.startswith("ad:publish:"))
    async def publish_ad(callback: CallbackQuery) -> None:
        user = callback.from_user
        if user is None:
            return
        ad_id = int(callback.data.split(":")[2])
        ad = await database.get_ad(ad_id)
        if ad is None:
            await callback.answer("Объявление не найдено.", show_alert=True)
            return
        if ad.author_id != user.id:
            await callback.answer("Вы не можете публиковать это объявление.", show_alert=True)
            return
        if ad.status == "pending":
            await callback.answer("Объявление уже на модерации.", show_alert=True)
            return
        if ad.status == "published":
            await callback.answer("Объявление уже опубликовано.", show_alert=True)
            return
        await database.update_ad_status(ad_id, "pending")
        await callback.message.answer(
            "Объявление отправлено модераторам. Мы уведомим, когда будет решение.",
            reply_markup=main_menu_keyboard(),
        )
        await callback.answer()
        caption = _build_caption(ad.description, ad.price, author_id=ad.author_id)
        await _send_ad_to_chat(
            bot=callback.message.bot,
            chat_id=settings.moderation_chat_id,
            ad=ad,
            caption=caption,
        )
        await callback.message.bot.send_message(
            chat_id=settings.moderation_chat_id,
            text=(
                f"Новая заявка на модерацию №{ad.ad_id} от пользователя "
                f"<a href='tg://user?id={ad.author_id}'>#{ad.author_id}</a>."
            ),
            parse_mode=ParseMode.HTML,
            reply_markup=moderation_keyboard(ad.ad_id),
        )

    @router.callback_query(F.data == SUBSCRIPTION_CHECK_CALLBACK)
    async def subscription_check(callback: CallbackQuery) -> None:
        user = callback.from_user
        if user is None or callback.message is None:
            return
        if not settings.required_channel_username:
            await callback.answer("Подписка не требуется.")
            return
        is_member = await _has_subscription(
            bot=callback.message.bot,
            user_id=user.id,
            channel_username=settings.required_channel_username,
        )
        if is_member:
            await callback.answer("Подписка подтверждена ✅")
            await callback.message.answer(
                "Спасибо! Теперь можно продолжить.",
                reply_markup=main_menu_keyboard(),
            )
        else:
            await callback.answer(
                "Не удалось подтвердить подписку. Убедитесь, что подписались, и попробуйте снова.",
                show_alert=True,
            )

    @router.callback_query(F.data.startswith("moderate:"))
    async def moderate(callback: CallbackQuery) -> None:
        moderator = callback.from_user
        if moderator is None:
            return
        if not _is_moderator(moderator.id, settings.moderator_ids):
            await callback.answer("Недостаточно прав.", show_alert=True)
            return
        _, action, ad_id_str = callback.data.split(":")
        ad = await database.get_ad(int(ad_id_str))
        if ad is None:
            await callback.answer("Объявление не найдено.", show_alert=True)
            return
        if ad.status != "pending":
            await callback.answer("Объявление уже обработано.", show_alert=True)
            return
        if action == "approve":
            await database.update_ad_status(ad.ad_id, "published", moderator_id=moderator.id)
            await _send_ad_to_chat(
                bot=callback.message.bot,
                chat_id=settings.marketplace_chat_id,
                ad=ad,
                caption=_build_caption(ad.description, ad.price, author_id=ad.author_id),
            )
            await callback.message.bot.send_message(
                chat_id=ad.author_id,
                text=(
                    f"Поздравляем! Объявление №{ad.ad_id} прошло модерацию "
                    "и опубликовано на площадке."
                ),
            )
            await callback.answer("Объявление опубликовано.")
        elif action == "reject":
            await database.update_ad_status(ad.ad_id, "rejected", moderator_id=moderator.id)
            await callback.message.bot.send_message(
                chat_id=ad.author_id,
                text=(
                    f"К сожалению, объявление №{ad.ad_id} отклонено модератором. "
                    "Проверь данные и отправь снова."
                ),
            )
            await callback.answer("Объявление отклонено.")
        else:
            await callback.answer("Неизвестное действие.", show_alert=True)

    return router


async def _send_media_preview(message: Message, photos: Sequence[str], caption: str) -> None:
    if not photos:
        await message.answer(caption, parse_mode=ParseMode.HTML)
        return
    if len(photos) == 1:
        await message.answer_photo(
            photos[0],
            caption=caption,
            parse_mode=ParseMode.HTML,
        )
        return
    media = [
        InputMediaPhoto(
            media=photo_id,
            caption=caption if idx == 0 else None,
            parse_mode=ParseMode.HTML,
        )
        for idx, photo_id in enumerate(photos)
    ]
    await message.answer_media_group(media)


async def _send_ad_to_chat(bot, chat_id: int, ad: Ad, caption: str) -> None:
    if not ad.photos:
        await bot.send_message(chat_id, caption, parse_mode=ParseMode.HTML)
        return
    if len(ad.photos) == 1:
        await bot.send_photo(
            chat_id=chat_id,
            photo=ad.photos[0],
            caption=caption,
            parse_mode=ParseMode.HTML,
        )
        return
    media = [
        InputMediaPhoto(
            media=photo_id,
            caption=caption if idx == 0 else None,
            parse_mode=ParseMode.HTML,
        )
        for idx, photo_id in enumerate(ad.photos)
    ]
    await bot.send_media_group(chat_id=chat_id, media=media)


def _build_caption(description: str, price: str, author_id: int | None = None) -> str:
    escaped_desc = html.escape(description)
    price_text = _format_price(price)
    caption = (
        f"<b>📄 Описание:</b> {escaped_desc}\n"
        f"<b>💵 Цена:</b> {price_text}"
    )
    if author_id:
        caption += f"\n<b>👤 Автор:</b> <a href='tg://user?id={author_id}'>написать</a>"
    return caption


def _is_moderator(user_id: int, moderators: Sequence[int]) -> bool:
    return user_id in set(moderators)


async def _ensure_subscription(
    message: Message,
    bot,
    user_id: int,
    settings: Settings,
) -> bool:
    if not settings.required_channel_username:
        return True
    is_member = await _has_subscription(
        bot=bot,
        user_id=user_id,
        channel_username=settings.required_channel_username,
    )
    if is_member:
        return True
    link = _get_channel_link(settings)
    await message.answer(
        (
            "Для использования бота подпишись на канал и нажми кнопку ниже."
        ),
        reply_markup=subscription_keyboard(link),
    )
    return False


async def _has_subscription(
    bot,
    user_id: int,
    channel_username: str,
) -> bool:
    chat_id = f"@{channel_username}"
    try:
        member = await bot.get_chat_member(chat_id, user_id)
    except TelegramBadRequest:
        return False
    return member.status not in {
        ChatMemberStatus.LEFT,
        ChatMemberStatus.KICKED,
    }


def _get_channel_link(settings: Settings) -> str:
    if settings.required_channel_link:
        return settings.required_channel_link
    if settings.required_channel_username:
        return f"https://t.me/{settings.required_channel_username}"
    return "https://t.me/"


def _format_price(value: str) -> str:
    if value in (PRICE_EXCHANGE_TEXT, PRICE_NEGOTIABLE_TEXT):
        return value
    digits = value.replace(" ", "")
    if digits.isdigit():
        formatted = f"{int(digits):,}".replace(",", " ")
        return f"{formatted} ₽"
    return value
