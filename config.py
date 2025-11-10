from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence


# === Редактируйте значения ниже, чтобы настроить бота ===
BOT_TOKEN = "8297858036:AAFzYMDktGKYlTPHOKWWFmq94NO7-BZH-K4"
MODERATION_CHAT_ID = -1003282434967
MARKETPLACE_CHAT_ID = -1003227133832
ADMIN_IDS = [5176827870]
# Если модераторы не указаны отдельно, будут использованы ADMIN_IDS
MODERATOR_IDS: list[int] = []
# Пользователь должен быть подписан на канал, чтобы пользоваться ботом.
# Укажите username без @ или оставьте пустым, чтобы отключить проверку.
REQUIRED_CHANNEL = "vapemarketpvl"
# ========================================================


@dataclass(slots=True)
class Settings:
    token: str
    admin_ids: Sequence[int]
    moderator_ids: Sequence[int]
    moderation_chat_id: int
    marketplace_chat_id: int
    required_channel_username: Optional[str]
    required_channel_link: Optional[str]


def load_settings() -> Settings:
    moderators = MODERATOR_IDS or ADMIN_IDS
    # удаляем дубликаты, сохраняя порядок
    deduped_mods: list[int] = []
    for _id in moderators:
        if _id not in deduped_mods:
            deduped_mods.append(_id)

    required_channel = REQUIRED_CHANNEL.strip().lstrip("@") if REQUIRED_CHANNEL else None
    required_link = (
        f"https://t.me/{required_channel}" if required_channel else None
    )

    return Settings(
        token=BOT_TOKEN,
        admin_ids=ADMIN_IDS,
        moderator_ids=deduped_mods,
        moderation_chat_id=MODERATION_CHAT_ID,
        marketplace_chat_id=MARKETPLACE_CHAT_ID,
        required_channel_username=required_channel,
        required_channel_link=required_link,
    )


settings = load_settings()
