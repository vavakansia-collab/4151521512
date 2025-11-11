from __future__ import annotations

import html
import re
from typing import Optional, Sequence

from aiogram import F, Router
from aiogram.enums import ChatMemberStatus, ParseMode
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    CallbackQuery,
    InputMediaPhoto,
    Message,
    ReplyKeyboardRemove,
)

from config import Settings
from database import Ad, Database
from keyboards import (
    AD_STATUS_ACTIVE,
    AD_STATUS_AVAILABLE,
    AD_STATUS_INACTIVE,
    AD_STATUS_SOLD,
    AD_TYPE_BUY,
    AD_TYPE_SELL,
    PRICE_EXCHANGE_TEXT,
    PRICE_NEGOTIABLE_TEXT,
    PUBLISH_BUTTON_TEXT,
    STATUS_ACTIVE_LABEL,
    STATUS_AVAILABLE_LABEL,
    STATUS_BUTTON_TEXT,
    STATUS_INACTIVE_LABEL,
    STATUS_SOLD_LABEL,
    SUBSCRIPTION_CHECK_CALLBACK,
    ad_status_keyboard,
    ad_type_keyboard,
    confirmation_keyboard,
    main_menu_keyboard,
    moderation_keyboard,
    photos_keyboard,
    price_choice_keyboard,
    publish_keyboard,
    subscription_keyboard,
)
from states import AdCreationState, AdStatusState, BuyRequestState


BOT_PROMO_LINE = "🤖 Разместить объявление: @vapemarketpvl_bot"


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

        await message.answer(
            "Что хотите сделать?",
            reply_markup=ad_type_keyboard(),
        )

    @router.message(F.text == STATUS_BUTTON_TEXT)
    async def request_status_change(message: Message, state: FSMContext) -> None:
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
        current_state = await state.get_state()
        if current_state and current_state != AdStatusState.waiting_for_link:
            await message.answer(
                "Сначала завершите текущее действие или нажмите «Отмена».",
            )
            return
        await state.set_state(AdStatusState.waiting_for_link)
        await message.answer(
            "Отправь ссылку на опубликованное объявление из канала. "
            "Для отмены введи «Отмена».",
            reply_markup=ReplyKeyboardRemove(),
        )

    @router.callback_query(F.data == AD_TYPE_SELL)
    async def choose_sell(callback: CallbackQuery, state: FSMContext) -> None:
        user = callback.from_user
        if user is None:
            return
        if await state.get_state():
            await callback.answer(
                "Сначала завершите текущее объявление или нажмите «Отмена».",
                show_alert=True,
            )
            return
        await state.set_state(AdCreationState.waiting_for_photos)
        await state.update_data(photos=[], ad_type="sell")
        await callback.message.answer(
            "Загрузи от 1 до 5 фото товара. После загрузки нажми «Готово».",
            reply_markup=photos_keyboard(),
        )
        await callback.answer()

    @router.callback_query(F.data == AD_TYPE_BUY)
    async def choose_buy(callback: CallbackQuery, state: FSMContext) -> None:
        user = callback.from_user
        if user is None:
            return
        if await state.get_state():
            await callback.answer(
                "Сначала завершите текущее объявление или нажмите «Отмена».",
                show_alert=True,
            )
            return
        await state.set_state(BuyRequestState.waiting_for_text)
        await state.update_data(ad_type="buy")
        await callback.message.answer(
            "Опишите, что хотите купить. Можно указать характеристики, бюджет, способы связи.\n"
            "Когда будете готовы, пришлите текст одним сообщением.",
            reply_markup=ReplyKeyboardRemove(),
        )
        await callback.answer()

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
        ad_type = data.get("ad_type", "sell")
        await message.answer(
            "Отлично, вот как будет выглядеть объявление.",
            reply_markup=ReplyKeyboardRemove(),
        )
        status_label = (
            STATUS_AVAILABLE_LABEL if ad_type == "sell" else STATUS_ACTIVE_LABEL
        )
        caption = _build_caption(
            description=data["description"],
            price=price_value,
            ad_type=ad_type,
            status_label=status_label,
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

    @router.message(AdStatusState.waiting_for_link, F.text)
    async def status_link_handler(message: Message, state: FSMContext) -> None:
        user = message.from_user
        if user is None:
            return
        text = (message.text or "").strip()
        if text.lower() == "отмена":
            await state.clear()
            await message.answer(
                "Изменение статуса отменено.",
                reply_markup=main_menu_keyboard(),
            )
            return

        message_id = _extract_message_id_from_input(text)
        if message_id is None and message.forward_from_chat:
            if message.forward_from_chat.id == settings.marketplace_chat_id:
                message_id = message.forward_from_message_id
        if message_id is None:
            await message.answer(
                "Не удалось определить номер сообщения. Отправь ссылку вида https://t.me/канал/123.",
            )
            return

        ad = await database.get_ad_by_marketplace_message(message_id)
        if ad is None or ad.author_id != user.id:
            await message.answer(
                "Объявление не найдено или вы не являетесь его автором.",
            )
            return
        if ad.marketplace_message_id is None:
            await message.answer("Не удалось найти публикацию объявления в канале.")
            return

        await state.clear()
        current_status = _resolve_status_label(ad)
        await message.answer(
            f"Текущий статус объявления №{ad.ad_id}: {current_status}\n"
            "Выбери новый статус кнопками ниже.",
            reply_markup=ad_status_keyboard(ad.ad_id, ad.ad_type, current_status),
        )
        await message.answer(
            "Главное меню доступно ниже.",
            reply_markup=main_menu_keyboard(),
        )


    @router.message(BuyRequestState.waiting_for_text, F.text)
    async def buy_request_text(message: Message, state: FSMContext) -> None:
        user = message.from_user
        if user is None:
            return
        text = message.text.strip()
        if text.lower() == "отмена":
            await state.clear()
            await message.answer(
                "Создание заявки отменено.",
                reply_markup=main_menu_keyboard(),
            )
            return
        if len(text) < 10:
            await message.answer("Опиши подробнее, что именно хочешь купить (минимум 10 символов).")
            return

        ad_id = await database.create_ad(
            author_id=user.id,
            description=text,
            price="",
            photos=[],
            ad_type="buy",
            status="pending",
            status_label=STATUS_ACTIVE_LABEL,
        )
        await state.clear()
        await message.answer(
            "Заявка на покупку отправлена модераторам. Уведомим, когда появится решение.",
            reply_markup=main_menu_keyboard(),
        )
        ad = await database.get_ad(ad_id)
        if ad is None:
            return
        caption = _build_caption(
            description=ad.description,
            price=ad.price or None,
            ad_type=ad.ad_type,
            status_label=_resolve_status_label(ad),
            author_id=ad.author_id,
        )
        await _send_ad_to_chat(
            bot=message.bot,
            chat_id=settings.moderation_chat_id,
            ad=ad,
            caption=caption,
        )
        await message.bot.send_message(
            chat_id=settings.moderation_chat_id,
            text=(
                f"Новая заявка на модерацию №{ad.ad_id} от пользователя "
                f"<a href='tg://user?id={ad.author_id}'>#{ad.author_id}</a> (покупка)."
            ),
            parse_mode=ParseMode.HTML,
            reply_markup=moderation_keyboard(ad.ad_id),
        )

    @router.message(BuyRequestState.waiting_for_text)
    async def buy_request_requires_text(message: Message) -> None:
        await message.answer(
            "Отправь текстовое описание того, что хочешь купить, или напиши «Отмена».",
        )

    @router.callback_query(AdCreationState.waiting_for_confirmation, F.data == "ad:save")
    async def save_ad(callback: CallbackQuery, state: FSMContext) -> None:
        user = callback.from_user
        if user is None:
            return
        data = await state.get_data()
        ad_type = data.get("ad_type", "sell")
        status_label = (
            STATUS_AVAILABLE_LABEL if ad_type == "sell" else STATUS_ACTIVE_LABEL
        )
        ad_id = await database.create_ad(
            author_id=user.id,
            description=data["description"],
            price=data["price"],
            photos=data["photos"],
            ad_type=ad_type,
            status_label=status_label,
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
        caption = _build_caption(
            ad.description,
            ad.price or None,
            ad.ad_type,
            status_label=_resolve_status_label(ad),
            author_id=ad.author_id,
        )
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

    @router.callback_query(F.data.startswith("adstatus:set:"))
    async def change_status_callback(callback: CallbackQuery) -> None:
        user = callback.from_user
        if user is None or callback.message is None:
            return
        _, _, ad_id_str, status_key = callback.data.split(":")
        try:
            ad_id = int(ad_id_str)
        except ValueError:
            await callback.answer("Некорректный идентификатор.", show_alert=True)
            return

        ad = await database.get_ad(ad_id)
        if ad is None:
            await callback.answer("Объявление недоступно.", show_alert=True)
            return
        if ad.author_id != user.id:
            await callback.answer("Вы не являетесь автором объявления.", show_alert=True)
            return
        if ad.marketplace_message_id is None:
            await callback.answer("Объявление ещё не опубликовано.", show_alert=True)
            return

        status_options = _get_status_options(ad.ad_type)
        new_status = status_options.get(status_key)
        if new_status is None:
            await callback.answer("Неизвестный статус.", show_alert=True)
            return

        if ad.status_label == new_status:
            await callback.answer("Статус уже установлен.")
            return

        await database.update_status_label(ad.ad_id, new_status)
        ad.status_label = new_status
        await _update_marketplace_message(
            bot=callback.message.bot,
            chat_id=settings.marketplace_chat_id,
            ad=ad,
        )
        await callback.message.edit_text(
            f"Статус объявления №{ad.ad_id}: {new_status}\n"
            "Можешь изменить снова при необходимости.",
            reply_markup=ad_status_keyboard(ad.ad_id, ad.ad_type, new_status),
        )
        await callback.answer("Статус обновлен.")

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
            message_id = await _send_ad_to_chat(
                bot=callback.message.bot,
                chat_id=settings.marketplace_chat_id,
                ad=ad,
                caption=_build_caption(
                    ad.description,
                    ad.price or None,
                    ad.ad_type,
                    status_label=_resolve_status_label(ad),
                    author_id=ad.author_id,
                ),
            )
            if message_id is not None:
                await database.set_marketplace_message(ad.ad_id, message_id)
                ad.marketplace_message_id = message_id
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
                    f"К сожалению, объявление №{ad.ad_id} отклонено модератором."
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


async def _send_ad_to_chat(bot, chat_id: int, ad: Ad, caption: str) -> Optional[int]:
    if not ad.photos:
        message = await bot.send_message(chat_id, caption, parse_mode=ParseMode.HTML)
        return message.message_id
    if len(ad.photos) == 1:
        message = await bot.send_photo(
            chat_id=chat_id,
            photo=ad.photos[0],
            caption=caption,
            parse_mode=ParseMode.HTML,
        )
        return message.message_id
    media = [
        InputMediaPhoto(
            media=photo_id,
            caption=caption if idx == 0 else None,
            parse_mode=ParseMode.HTML,
        )
        for idx, photo_id in enumerate(ad.photos)
    ]
    messages = await bot.send_media_group(chat_id=chat_id, media=media)
    if messages:
        return messages[0].message_id
    return None


async def _update_marketplace_message(bot, chat_id: int, ad: Ad) -> None:
    if ad.marketplace_message_id is None:
        return
    caption = _build_caption(
        description=ad.description,
        price=ad.price or None,
        ad_type=ad.ad_type,
        status_label=_resolve_status_label(ad),
        author_id=ad.author_id,
    )
    try:
        if ad.photos:
            await bot.edit_message_caption(
                chat_id=chat_id,
                message_id=ad.marketplace_message_id,
                caption=caption,
                parse_mode=ParseMode.HTML,
            )
        else:
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=ad.marketplace_message_id,
                text=caption,
                parse_mode=ParseMode.HTML,
            )
    except TelegramBadRequest:
        pass


def _build_caption(
    description: str,
    price: str | None,
    ad_type: str,
    status_label: str | None = None,
    author_id: int | None = None,
) -> str:
    escaped_desc = html.escape(description)
    type_label = "Покупка" if ad_type == "buy" else "Продажа"
    parts = [f"<b>📦 Тип:</b> {type_label}", f"<b>📄 Описание:</b> {escaped_desc}"]
    if price:
        price_text = _format_price(price)
        parts.append(f"<b>💵 Цена:</b> {price_text}")
    if status_label:
        parts.append(f"<b>📊 Статус:</b> {status_label}")
    if author_id:
        parts.append(f"<b>👤 Автор:</b> <a href='tg://user?id={author_id}'>написать</a>")
    parts.append(BOT_PROMO_LINE)
    return "\n".join(parts)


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
    channel_ref = (
        f" @{settings.required_channel_username}"
        if settings.required_channel_username
        else ""
    )
    await message.answer(
        (
            f"Для использования бота подпишись на канал{channel_ref} и нажми кнопку ниже."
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


def _resolve_status_label(ad: Ad) -> Optional[str]:
    if ad.ad_type == "sell":
        return ad.status_label or STATUS_AVAILABLE_LABEL
    return ad.status_label or STATUS_ACTIVE_LABEL


def _get_status_options(ad_type: str) -> dict[str, str]:
    if ad_type == "buy":
        return {
            AD_STATUS_ACTIVE: STATUS_ACTIVE_LABEL,
            AD_STATUS_INACTIVE: STATUS_INACTIVE_LABEL,
        }
    return {
        AD_STATUS_AVAILABLE: STATUS_AVAILABLE_LABEL,
        AD_STATUS_SOLD: STATUS_SOLD_LABEL,
    }


def _extract_message_id_from_input(text: str) -> Optional[int]:
    stripped = text.strip()
    if stripped.isdigit():
        return int(stripped)
    pattern = re.compile(r"(?:https?://)?t\.me/(?:c/\d+/|[\w_]+/)(\d+)")
    match = pattern.search(stripped)
    if match:
        try:
            return int(match.group(1))
        except ValueError:
            return None
    return None
