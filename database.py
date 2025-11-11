from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import aiosqlite

DB_PATH = Path("bot.db")


@dataclass(slots=True)
class Ad:
    ad_id: int
    author_id: int
    description: str
    price: str
    photos: list[str]
    status: str
    created_at: str
    updated_at: str
    moderator_id: Optional[int]
    rejection_reason: Optional[str]
    ad_type: str
    status_label: Optional[str]
    marketplace_message_id: Optional[int]


class Database:
    def __init__(self, path: Path | str = DB_PATH) -> None:
        self.path = Path(path)
        self._init_lock = asyncio.Lock()
        self._initialised = False

    async def init(self) -> None:
        async with self._init_lock:
            if self._initialised:
                return
            async with aiosqlite.connect(self.path) as db:
                await db.execute("PRAGMA foreign_keys = ON;")
                await db.execute(
                    """
                    CREATE TABLE IF NOT EXISTS users (
                        user_id INTEGER PRIMARY KEY,
                        username TEXT,
                        full_name TEXT,
                        registered_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    );
                    """
                )
                await db.execute(
                    """
                    CREATE TABLE IF NOT EXISTS ads (
                        ad_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        author_id INTEGER NOT NULL,
                        description TEXT NOT NULL,
                        price TEXT NOT NULL,
                        photos TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'draft',
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        moderator_id INTEGER,
                        rejection_reason TEXT,
                        ad_type TEXT NOT NULL DEFAULT 'sell',
                        status_label TEXT,
                        marketplace_message_id INTEGER,
                        FOREIGN KEY (author_id) REFERENCES users (user_id)
                    );
                    """
                )
                await self._ensure_ads_columns(db)
                await db.commit()
            self._initialised = True

    async def add_user(
        self,
        user_id: int,
        username: Optional[str],
        full_name: Optional[str],
    ) -> None:
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                INSERT INTO users (user_id, username, full_name, registered_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    username=excluded.username,
                    full_name=excluded.full_name;
                """,
                (user_id, username, full_name, datetime.utcnow()),
            )
            await db.commit()

    async def create_ad(
        self,
        author_id: int,
        description: str,
        price: str,
        photos: list[str],
        ad_type: str = "sell",
        status: str = "draft",
        status_label: Optional[str] = None,
    ) -> int:
        await self.init()
        photos_json = json.dumps(photos)
        async with aiosqlite.connect(self.path) as db:
            cursor = await db.execute(
                """
                INSERT INTO ads (
                    author_id,
                    description,
                    price,
                    photos,
                    status,
                    created_at,
                    updated_at,
                    ad_type,
                    status_label
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    author_id,
                    description,
                    price,
                    photos_json,
                    status,
                    datetime.utcnow(),
                    datetime.utcnow(),
                    ad_type,
                    status_label,
                ),
            )
            await db.commit()
            return cursor.lastrowid

    async def get_ad(self, ad_id: int) -> Optional[Ad]:
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM ads WHERE ad_id = ?;", (ad_id,)
            ) as cursor:
                row = await cursor.fetchone()
                if row is None:
                    return None
                return self._row_to_ad(row)

    async def update_ad_status(
        self,
        ad_id: int,
        status: str,
        moderator_id: Optional[int] = None,
        rejection_reason: Optional[str] = None,
    ) -> None:
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                UPDATE ads
                SET status = ?,
                    moderator_id = ?,
                    rejection_reason = ?,
                    updated_at = ?
                WHERE ad_id = ?;
                """,
                (
                    status,
                    moderator_id,
                    rejection_reason,
                    datetime.utcnow(),
                    ad_id,
                ),
            )
            await db.commit()

    async def list_user_ads(self, author_id: int) -> list[Ad]:
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM ads WHERE author_id = ? ORDER BY created_at DESC;",
                (author_id,),
            ) as cursor:
                rows = await cursor.fetchall()
                return [self._row_to_ad(row) for row in rows]

    def _row_to_ad(self, row: aiosqlite.Row) -> Ad:
        photos_raw = row["photos"] or "[]"
        photos: list[str]
        try:
            photos = json.loads(photos_raw)
        except json.JSONDecodeError:
            photos = []
        return Ad(
            ad_id=row["ad_id"],
            author_id=row["author_id"],
            description=row["description"],
            price=str(row["price"]),
            photos=photos,
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            moderator_id=row["moderator_id"],
            rejection_reason=row["rejection_reason"],
            ad_type=row["ad_type"] if "ad_type" in row.keys() else "sell",
            status_label=row["status_label"] if "status_label" in row.keys() else None,
            marketplace_message_id=row["marketplace_message_id"]
            if "marketplace_message_id" in row.keys()
            else None,
        )

    async def _ensure_ads_columns(self, db: aiosqlite.Connection) -> None:
        async with db.execute("PRAGMA table_info(ads);") as cursor:
            columns = [row[1] async for row in cursor]
        if "ad_type" not in columns:
            await db.execute(
                "ALTER TABLE ads ADD COLUMN ad_type TEXT NOT NULL DEFAULT 'sell';"
            )
        if "status_label" not in columns:
            await db.execute("ALTER TABLE ads ADD COLUMN status_label TEXT;")
        if "marketplace_message_id" not in columns:
            await db.execute("ALTER TABLE ads ADD COLUMN marketplace_message_id INTEGER;")

    async def get_ad_by_marketplace_message(
        self, message_id: int
    ) -> Optional[Ad]:
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute(
                "SELECT * FROM ads WHERE marketplace_message_id = ?;",
                (message_id,),
            ) as cursor:
                row = await cursor.fetchone()
                if row is None:
                    return None
                return self._row_to_ad(row)

    async def set_marketplace_message(self, ad_id: int, message_id: int) -> None:
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                UPDATE ads
                SET marketplace_message_id = ?, updated_at = ?
                WHERE ad_id = ?;
                """,
                (message_id, datetime.utcnow(), ad_id),
            )
            await db.commit()

    async def update_status_label(self, ad_id: int, status_label: str) -> None:
        await self.init()
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                """
                UPDATE ads
                SET status_label = ?, updated_at = ?
                WHERE ad_id = ?;
                """,
                (status_label, datetime.utcnow(), ad_id),
            )
            await db.commit()
