
import aiosqlite
import asyncio
from datetime import datetime

DB_NAME = "database.db"

# Bir vaqtda juftlash jarayonlarini boshqarish
MATCH_LOCK = asyncio.Lock()


async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                country TEXT NOT NULL,
                age_group TEXT NOT NULL,
                gender TEXT,
                is_searching INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS chats (
                user_id INTEGER PRIMARY KEY,
                partner_id INTEGER NOT NULL
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS blocks (
                blocker_id INTEGER NOT NULL,
                blocked_id INTEGER NOT NULL,
                PRIMARY KEY (blocker_id, blocked_id)
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reporter_id INTEGER NOT NULL,
                reported_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        await db.commit()


async def save_user(
    user_id: int,
    country: str,
    age_group: str,
    gender: str = None,
    name: str = "Foydalanuvchi"
):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT INTO users (
                user_id, name, country,
                age_group, gender, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                name = excluded.name,
                country = excluded.country,
                age_group = excluded.age_group,
                gender = excluded.gender
        """, (
            user_id,
            name,
            country,
            age_group,
            gender,
            datetime.utcnow().isoformat()
        ))
        await db.commit()


async def get_user(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row

        cursor = await db.execute(
            "SELECT * FROM users WHERE user_id = ?",
            (user_id,)
        )

        return await cursor.fetchone()


async def set_searching(user_id: int, searching: bool):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            UPDATE users
            SET is_searching = ?
            WHERE user_id = ?
        """, (int(searching), user_id))

        await db.commit()


async def find_partner(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        db.row_factory = aiosqlite.Row

        cursor = await db.execute("""
            SELECT u.user_id
            FROM users u
            WHERE u.is_searching = 1
              AND u.user_id != ?

              AND u.age_group = (
                  SELECT age_group
                  FROM users
                  WHERE user_id = ?
              )

              AND NOT EXISTS (
                  SELECT 1 FROM chats c
                  WHERE c.user_id = u.user_id
              )

              AND NOT EXISTS (
                  SELECT 1 FROM blocks b
                  WHERE
                    (b.blocker_id = ? AND b.blocked_id = u.user_id)
                    OR
                    (b.blocker_id = u.user_id AND b.blocked_id = ?)
              )

            ORDER BY RANDOM()
            LIMIT 1
        """, (user_id, user_id, user_id, user_id))

        result = await cursor.fetchone()

        return result["user_id"] if result else None


async def create_chat(user_id: int, partner_id: int):
    async with MATCH_LOCK:
        async with aiosqlite.connect(DB_NAME) as db:
            await db.execute("BEGIN IMMEDIATE")

            cursor = await db.execute("""
                SELECT user_id
                FROM chats
                WHERE user_id IN (?, ?)
            """, (user_id, partner_id))

            existing = await cursor.fetchall()

            if existing:
                await db.rollback()
                return False

            cursor = await db.execute("""
                SELECT user_id
                FROM users
                WHERE user_id IN (?, ?)
                  AND is_searching = 1
            """, (user_id, partner_id))

            searching = await cursor.fetchall()

            if len(searching) != 2:
                await db.rollback()
                return False

            await db.execute("""
                INSERT INTO chats (user_id, partner_id)
                VALUES (?, ?), (?, ?)
            """, (user_id, partner_id, partner_id, user_id))

            await db.execute("""
                UPDATE users
                SET is_searching = 0
                WHERE user_id IN (?, ?)
            """, (user_id, partner_id))

            await db.commit()
            return True


async def get_partner(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("""
            SELECT partner_id
            FROM chats
            WHERE user_id = ?
        """, (user_id,))

        row = await cursor.fetchone()

        return row[0] if row else None


async def end_chat(user_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("BEGIN IMMEDIATE")

        cursor = await db.execute("""
            SELECT partner_id
            FROM chats
            WHERE user_id = ?
        """, (user_id,))

        row = await cursor.fetchone()
        partner_id = row[0] if row else None

        await db.execute("""
            DELETE FROM chats
            WHERE user_id = ? OR user_id = ?
        """, (user_id, partner_id if partner_id else user_id))

        await db.execute("""
            UPDATE users
            SET is_searching = 0
            WHERE user_id = ?
        """, (user_id,))

        await db.commit()

        return partner_id


async def add_block(blocker_id: int, blocked_id: int):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT OR IGNORE INTO blocks
            (blocker_id, blocked_id)
            VALUES (?, ?)
        """, (blocker_id, blocked_id))

        await db.commit()


async def add_report(
    reporter_id: int,
    reported_id: int,
    reason: str
):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
            INSERT INTO reports (
                reporter_id,
                reported_id,
                reason,
                created_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            reporter_id,
            reported_id,
            reason,
            datetime.utcnow().isoformat()
        ))

        await db.commit()


async def get_statistics():
    async with aiosqlite.connect(DB_NAME) as db:
        users = await db.execute(
            "SELECT COUNT(*) FROM users"
        )

        searching = await db.execute(
            "SELECT COUNT(*) FROM users WHERE is_searching = 1"
        )

        chats = await db.execute(
            "SELECT COUNT(*) FROM chats"
        )

        reports = await db.execute(
            "SELECT COUNT(*) FROM reports"
        )

        return {
            "users": (await users.fetchone())[0],
            "searching": (await searching.fetchone())[0],
            "chats": (await chats.fetchone())[0] // 2,
            "reports": (await reports.fetchone())[0]
        }
