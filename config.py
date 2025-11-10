from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


# === Редактируйте значения ниже, чтобы настроить бота ===
BOT_TOKEN = "8297858036:AAFzYMDktGKYlTPHOKWWFmq94NO7-BZH-K4"
MODERATION_CHAT_ID = -1003282434967
MARKETPLACE_CHAT_ID = -1003227133832
ADMIN_IDS = [5176827870]
# Если модераторы не указаны отдельно, будут использованы ADMIN_IDS
MODERATOR_IDS: list[int] = []
# ========================================================


@dataclass(slots=True)
class Settings:
    token: str
    admin_ids: Sequence[int]
    moderator_ids: Sequence[int]
    moderation_chat_id: int
    marketplace_chat_id: int


def load_settings() -> Settings:
    moderators = MODERATOR_IDS or ADMIN_IDS
    # удаляем дубликаты, сохраняя порядок
    deduped_mods: list[int] = []
    for _id in moderators:
        if _id not in deduped_mods:
            deduped_mods.append(_id)

    return Settings(
        token=BOT_TOKEN,
        admin_ids=ADMIN_IDS,
        moderator_ids=deduped_mods,
        moderation_chat_id=MODERATION_CHAT_ID,
        marketplace_chat_id=MARKETPLACE_CHAT_ID,
    )


settings = load_settings()
