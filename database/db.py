
import json
import aiosqlite
from cryptography.fernet import Fernet

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import time
from config.settings import DATABASE_PATH, AI_ENCRYPTION_KEY


def utc_now():
    return datetime.now(timezone.utc)


def to_iso(value):
    return value.isoformat()


async def init_db():
    async with aiosqlite.connect(DATABASE_PATH) as db:

        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS bot_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS force_join_chats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT UNIQUE NOT NULL,
                chat_title TEXT,
                chat_type TEXT,
                invite_link TEXT
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS support_tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                message TEXT NOT NULL,
                status TEXT DEFAULT 'open',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # محصولات قابل فروش
        await db.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price INTEGER NOT NULL,
                duration_days INTEGER NOT NULL,
                features TEXT NOT NULL DEFAULT '[]',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # اشتراک گروه‌های خریداری‌شده
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL UNIQUE,
                owner_id INTEGER NOT NULL,
                product_id INTEGER,
                product_name TEXT NOT NULL,
                price INTEGER NOT NULL,
                duration_days INTEGER NOT NULL,
                features TEXT NOT NULL DEFAULT '[]',
                started_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                reminder_sent_for TEXT,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(product_id) REFERENCES products(id)
            )
        """)

        # مهاجرت امن دیتابیس‌های قبلی: وضعیت اختصاصی هر گروه
        async with db.execute("PRAGMA table_info(group_subscriptions)") as cursor:
            columns = {row[1] for row in await cursor.fetchall()}
        if "bot_enabled" not in columns:
            await db.execute(
                "ALTER TABLE group_subscriptions ADD COLUMN bot_enabled INTEGER NOT NULL DEFAULT 1"
            )

        await db.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                user_id INTEGER PRIMARY KEY,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        async with db.execute("PRAGMA table_info(admins)") as cursor:
            columns = [row[1] for row in await cursor.fetchall()]
        if "full_name" not in columns:
            await db.execute("ALTER TABLE admins ADD COLUMN full_name TEXT")
        if "username" not in columns:
            await db.execute("ALTER TABLE admins ADD COLUMN username TEXT")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS vip_members (
                user_id INTEGER PRIMARY KEY,
                added_by INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_moderators (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                added_by INTEGER NOT NULL,
                moderator_type TEXT NOT NULL DEFAULT 'permanent',
                expires_at INTEGER DEFAULT NULL,
                permissions TEXT NOT NULL DEFAULT '{}',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (chat_id, user_id)
            )
        """)
        await db.execute("""CREATE TABLE IF NOT EXISTS group_vip_members (
            chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, added_by INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (chat_id, user_id))""")
        await db.execute("""CREATE TABLE IF NOT EXISTS group_member_permissions (
            chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, permission_key TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (chat_id, user_id, permission_key))""")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS admin_permissions (
                user_id INTEGER NOT NULL,
                permission_key TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (user_id, permission_key),
                FOREIGN KEY(user_id) REFERENCES admins(user_id) ON DELETE CASCADE
            )
        """)
        await db.execute("""CREATE TABLE IF NOT EXISTS group_bans (
            chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, added_by INTEGER NOT NULL,
            reason TEXT DEFAULT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (chat_id, user_id))""")
        await db.execute("""CREATE TABLE IF NOT EXISTS group_warnings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, warned_by INTEGER NOT NULL,
            reason TEXT DEFAULT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS group_warning_settings (
            chat_id INTEGER PRIMARY KEY, warning_limit INTEGER NOT NULL DEFAULT 5,
            action TEXT NOT NULL DEFAULT 'ban', updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        await db.execute("""CREATE TABLE IF NOT EXISTS group_mutes (
            chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, muted_by INTEGER NOT NULL,
            expires_at INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (chat_id, user_id))""")
        async with db.execute("PRAGMA table_info(group_vip_members)") as cursor:
            vip_columns = [row[1] for row in await cursor.fetchall()]
        if "expires_at" not in vip_columns:
            await db.execute("ALTER TABLE group_vip_members ADD COLUMN expires_at INTEGER DEFAULT NULL")
        await db.execute("""CREATE TABLE IF NOT EXISTS group_owners (
            chat_id INTEGER NOT NULL, user_id INTEGER NOT NULL, added_by INTEGER NOT NULL,
            expires_at INTEGER DEFAULT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (chat_id, user_id))""")

        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_trials (
                chat_id INTEGER PRIMARY KEY,
                owner_id INTEGER,
                started_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                expired_notified INTEGER NOT NULL DEFAULT 0
            )
        """)
        await db.execute("""CREATE TABLE IF NOT EXISTS group_word_filters (
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL,
            word TEXT NOT NULL COLLATE NOCASE,
            punishment TEXT NOT NULL DEFAULT 'delete', added_by INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(chat_id, word))""")
        await db.execute("""CREATE TABLE IF NOT EXISTS group_filter_sessions (
            chat_id INTEGER PRIMARY KEY, admin_id INTEGER NOT NULL,
            punishment TEXT NOT NULL DEFAULT 'delete',
            started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_ai_keys (
                chat_id INTEGER PRIMARY KEY,
                encrypted_api_key TEXT NOT NULL,
                model TEXT NOT NULL DEFAULT 'openai/gpt-4o-mini',
                is_enabled INTEGER NOT NULL DEFAULT 1,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_locks (
                chat_id INTEGER NOT NULL,
                lock_key TEXT NOT NULL,
                is_locked INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (chat_id, lock_key)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_moderation_settings (
                chat_id INTEGER PRIMARY KEY,
                flood_enabled INTEGER NOT NULL DEFAULT 1,
                flood_limit INTEGER NOT NULL DEFAULT 7,
                flood_window INTEGER NOT NULL DEFAULT 5,
                flood_mute_seconds INTEGER NOT NULL DEFAULT 60,
                spam_enabled INTEGER NOT NULL DEFAULT 1,
                spam_repeat_limit INTEGER NOT NULL DEFAULT 3,
                spam_window INTEGER NOT NULL DEFAULT 30,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_user_stats (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT,
                message_count INTEGER NOT NULL DEFAULT 0,
                joined_at INTEGER,
                first_seen_at INTEGER,
                last_seen_at INTEGER,
                PRIMARY KEY (chat_id, user_id)
            )
        """)
        async with db.execute("PRAGMA table_info(group_moderation_settings)") as cursor:
            moderation_columns = {row[1] for row in await cursor.fetchall()}
        for column, definition in {
            "link_enabled": "INTEGER NOT NULL DEFAULT 1",
            "ads_enabled": "INTEGER NOT NULL DEFAULT 1",
            "repeat_punishment": "TEXT NOT NULL DEFAULT 'delete'",
            "link_punishment": "TEXT NOT NULL DEFAULT 'delete'",
            "ads_punishment": "TEXT NOT NULL DEFAULT 'delete'",
            "flood_punishment": "TEXT NOT NULL DEFAULT 'mute'",
        }.items():
            if column not in moderation_columns:
                await db.execute(f"ALTER TABLE group_moderation_settings ADD COLUMN {column} {definition}")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_welcome_settings (
                chat_id INTEGER PRIMARY KEY,
                is_enabled INTEGER NOT NULL DEFAULT 0,
                welcome_text TEXT DEFAULT 'سلام !mention به گروه !groupname خوش آمدی 🌹',
                delay_seconds INTEGER NOT NULL DEFAULT 0,
                media_type TEXT DEFAULT NULL,
                media_file_id TEXT DEFAULT NULL,
                group_rules TEXT DEFAULT '',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_security_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT,
                violation_type TEXT NOT NULL,
                punishment TEXT NOT NULL,
                created_at INTEGER NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_message_events (
                chat_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                event_date TEXT NOT NULL,
                message_count INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (chat_id, user_id, event_date)
            )
        """)
        await db.execute("""CREATE TABLE IF NOT EXISTS group_member_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL, actor_id INTEGER, event_type TEXT NOT NULL,
            invite_link TEXT, created_at INTEGER NOT NULL)""")
        async with db.execute("PRAGMA table_info(group_message_events)") as cursor:
            event_columns = {row[1] for row in await cursor.fetchall()}
        for column in ("forwarded", "video", "video_note", "audio", "voice", "photo", "animation", "sticker", "animated_sticker"):
            if column not in event_columns:
                await db.execute(f"ALTER TABLE group_message_events ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS group_invite_links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                invite_link TEXT NOT NULL UNIQUE,
                link_name TEXT NOT NULL,
                link_type TEXT NOT NULL,
                created_by INTEGER NOT NULL,
                creator_name TEXT,
                expire_date INTEGER DEFAULT NULL,
                member_limit INTEGER DEFAULT NULL,
                creates_join_request INTEGER NOT NULL DEFAULT 0,
                is_revoked INTEGER NOT NULL DEFAULT 0,
                created_at INTEGER NOT NULL
            )
        """)

        await db.execute("""
            INSERT OR IGNORE INTO bot_settings
            (setting_key, setting_value)
            VALUES
            ('group_exit_enabled', '1'),
            ('group_exit_message',
             'سلام! این ربات اجازه فعالیت در گروه‌ها را ندارد و اکنون خارج می‌شود.'),
            ('force_join_enabled', '0'),
            ('force_join_text', 'برای استفاده از ربات ابتدا در کانال‌های زیر عضو شوید.'),
            ('bot_enabled', '1')
        """)

        await db.commit()


# =====================================
# USERS
# =====================================

async def add_user(user_id, username, first_name):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT OR IGNORE INTO users
            (user_id, username, first_name)
            VALUES (?, ?, ?)
        """, (user_id, username, first_name))
        await db.commit()


# =====================================
# BOT SETTINGS
# =====================================

async def get_setting(key):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute(
            "SELECT setting_value FROM bot_settings WHERE setting_key = ?",
            (key,)
        ) as cursor:
            result = await cursor.fetchone()
            return result[0] if result else None


async def set_setting(key, value):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO bot_settings (setting_key, setting_value)
            VALUES (?, ?)
            ON CONFLICT(setting_key)
            DO UPDATE SET setting_value = excluded.setting_value
        """, (key, str(value)))
        await db.commit()


async def is_bot_enabled():
    value = await get_setting("bot_enabled")
    if value is None:
        await set_setting("bot_enabled", "1")
        return True
    return str(value) == "1"


async def set_bot_enabled(enabled: bool):
    await set_setting("bot_enabled", "1" if enabled else "0")


async def init_group_locks_db():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS group_locks (
            chat_id INTEGER NOT NULL, lock_key TEXT NOT NULL,
            is_locked INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (chat_id, lock_key))""")
        await db.commit()


async def set_group_lock(chat_id: int, lock_key: str, enabled: bool):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""INSERT INTO group_locks (chat_id, lock_key, is_locked)
            VALUES (?, ?, ?) ON CONFLICT(chat_id, lock_key)
            DO UPDATE SET is_locked = excluded.is_locked""",
            (int(chat_id), lock_key, 1 if enabled else 0))
        await db.commit()


async def get_group_locks(chat_id: int) -> dict:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT lock_key, is_locked FROM group_locks WHERE chat_id = ?", (int(chat_id),)) as cur:
            return {row[0]: bool(row[1]) for row in await cur.fetchall()}


async def is_group_lock_enabled(chat_id: int, lock_key: str) -> bool:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT is_locked FROM group_locks WHERE chat_id = ? AND lock_key = ?", (int(chat_id), lock_key)) as cur:
            row = await cur.fetchone()
    return bool(row and row[0])


MODERATION_DEFAULTS = {
    "flood_enabled": 1, "flood_limit": 7, "flood_window": 5,
    "flood_mute_seconds": 60, "spam_enabled": 1,
    "spam_repeat_limit": 3, "spam_window": 30,
}


async def get_group_moderation_settings(chat_id: int) -> dict:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("INSERT OR IGNORE INTO group_moderation_settings (chat_id) VALUES (?)", (int(chat_id),))
        await db.commit()
        async with db.execute("SELECT * FROM group_moderation_settings WHERE chat_id = ?", (int(chat_id),)) as cur:
            row = await cur.fetchone()
    return dict(row)


async def update_group_moderation_setting(chat_id: int, setting_key: str, value):
    if setting_key not in MODERATION_DEFAULTS:
        raise ValueError("تنظیم امنیتی نامعتبر است.")
    if setting_key.endswith("_enabled"):
        if not isinstance(value, bool):
            raise ValueError("وضعیت باید True یا False باشد.")
        value = int(value)
    else:
        value = int(value)
        if value < 1:
            raise ValueError("مقدار باید حداقل یک باشد.")
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO group_moderation_settings (chat_id) VALUES (?)", (int(chat_id),))
        await db.execute(f"UPDATE group_moderation_settings SET {setting_key} = ?, updated_at = CURRENT_TIMESTAMP WHERE chat_id = ?", (value, int(chat_id)))
        await db.commit()


def _ai_cipher():
    if not AI_ENCRYPTION_KEY:
        raise RuntimeError("AI_ENCRYPTION_KEY در .env تعریف نشده است.")
    return Fernet(AI_ENCRYPTION_KEY.encode())


async def init_ai_keys_db():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS group_ai_keys (
            chat_id INTEGER PRIMARY KEY, encrypted_api_key TEXT NOT NULL,
            model TEXT NOT NULL DEFAULT 'openai/gpt-4o-mini',
            is_enabled INTEGER NOT NULL DEFAULT 1,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        await db.commit()


async def save_group_ai_key(chat_id: int, api_key: str, model="openai/gpt-4o-mini"):
    encrypted = _ai_cipher().encrypt(api_key.strip().encode()).decode()
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""INSERT INTO group_ai_keys
            (chat_id, encrypted_api_key, model, is_enabled, updated_at)
            VALUES (?, ?, ?, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(chat_id) DO UPDATE SET encrypted_api_key=excluded.encrypted_api_key,
            model=excluded.model, is_enabled=1, updated_at=CURRENT_TIMESTAMP""",
            (int(chat_id), encrypted, model))
        await db.commit()


async def get_group_ai_config(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_ai_keys WHERE chat_id = ?", (int(chat_id),)) as cur:
            row = await cur.fetchone()
    if not row:
        return None
    try:
        key = _ai_cipher().decrypt(row['encrypted_api_key'].encode()).decode()
    except Exception:
        return None
    return {'api_key': key, 'model': row['model'], 'is_enabled': bool(row['is_enabled'])}


async def delete_group_ai_key(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_ai_keys WHERE chat_id = ?", (int(chat_id),))
        await db.commit()


async def set_group_ai_status(chat_id: int, enabled: bool):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("UPDATE group_ai_keys SET is_enabled = ? WHERE chat_id = ?", (1 if enabled else 0, int(chat_id)))
        await db.commit()


async def get_all_group_ai_keys():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT chat_id, model, is_enabled, updated_at FROM group_ai_keys ORDER BY updated_at DESC") as cur:
            return await cur.fetchall()


async def create_group_trial(chat_id: int, owner_id: int | None = None):
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=3)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT OR IGNORE INTO group_trials
            (chat_id, owner_id, started_at, expires_at, status)
            VALUES (?, ?, ?, ?, 'active')
        """, (chat_id, owner_id, now.isoformat(), expires.isoformat()))
        await db.commit()


async def get_group_trial(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_trials WHERE chat_id = ?", (chat_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def get_expired_group_trials():
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_trials WHERE status = 'active' AND expires_at <= ?", (now,)) as cursor:
            return [dict(row) for row in await cursor.fetchall()]


async def mark_group_trial_expired(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("UPDATE group_trials SET status = 'expired' WHERE chat_id = ?", (chat_id,))
        await db.commit()


# =====================================
# SUPPORT TICKETS
# =====================================

async def create_support_ticket(user_id, message):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO support_tickets (user_id, message) VALUES (?, ?)",
            (user_id, message)
        )
        await db.commit()
        return cursor.lastrowid


async def get_support_ticket(ticket_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("""
            SELECT id, user_id, message
            FROM support_tickets
            WHERE id = ?
        """, (ticket_id,)) as cursor:
            return await cursor.fetchone()


async def get_open_support_tickets():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("""
            SELECT id, user_id, message, created_at
            FROM support_tickets
            WHERE status = 'open'
            ORDER BY id DESC
        """) as cursor:
            return await cursor.fetchall()


# =====================================
# FORCE JOIN
# =====================================

async def add_force_join_chat(
    chat_id,
    chat_title,
    chat_type,
    invite_link=None
):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT OR IGNORE INTO force_join_chats
            (chat_id, chat_title, chat_type, invite_link)
            VALUES (?, ?, ?, ?)
        """, (str(chat_id), chat_title, chat_type, invite_link))
        await db.commit()


async def get_force_join_chats():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("""
            SELECT id, chat_id, chat_title, chat_type, invite_link
            FROM force_join_chats
            ORDER BY id DESC
        """) as cursor:
            return await cursor.fetchall()


async def delete_force_join_chat(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "DELETE FROM force_join_chats WHERE id = ?",
            (chat_id,)
        )
        await db.commit()


# =====================================
# PRODUCTS
# =====================================

async def add_product(name, price, duration_days, features):
    """
    features نمونه:
    ["main_bot", "music_bot"]
    """
    if not name or price < 0 or duration_days < 1:
        raise ValueError("اطلاعات محصول معتبر نیست.")

    features_json = json.dumps(
        features,
        ensure_ascii=False
    )

    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO products
            (name, price, duration_days, features)
            VALUES (?, ?, ?, ?)
        """, (name.strip(), int(price), int(duration_days), features_json))

        await db.commit()
        return cursor.lastrowid


async def get_product(product_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("""
            SELECT id, name, price, duration_days, features, is_active
            FROM products
            WHERE id = ?
        """, (product_id,)) as cursor:
            row = await cursor.fetchone()

    if not row:
        return None

    return {
        "id": row[0],
        "name": row[1],
        "price": row[2],
        "duration_days": row[3],
        "features": json.loads(row[4]),
        "is_active": bool(row[5])
    }


async def get_products(active_only=False):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        query = """
            SELECT id, name, price, duration_days, features, is_active
            FROM products
        """

        if active_only:
            query += " WHERE is_active = 1"

        query += " ORDER BY id DESC"

        async with db.execute(query) as cursor:
            rows = await cursor.fetchall()

    return [
        {
            "id": row[0],
            "name": row[1],
            "price": row[2],
            "duration_days": row[3],
            "features": json.loads(row[4]),
            "is_active": bool(row[5])
        }
        for row in rows
    ]


async def update_product(
    product_id,
    name,
    price,
    duration_days,
    features
):
    if not name or price < 0 or duration_days < 1:
        raise ValueError("اطلاعات محصول معتبر نیست.")

    features_json = json.dumps(
        features,
        ensure_ascii=False
    )

    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            UPDATE products
            SET name = ?,
                price = ?,
                duration_days = ?,
                features = ?
            WHERE id = ?
        """, (
            name.strip(),
            int(price),
            int(duration_days),
            features_json,
            product_id
        ))
        await db.commit()


async def set_product_active(product_id, active):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            UPDATE products
            SET is_active = ?
            WHERE id = ?
        """, (1 if active else 0, product_id))
        await db.commit()


# =====================================
# GROUP SUBSCRIPTIONS
# =====================================

async def create_group_subscription(
    chat_id,
    owner_id,
    product_id
):
    """
    ثبت خرید تأییدشده توسط ادمین.
    اگر گروه قبلاً اشتراک داشته باشد، اشتراک جدید از امروز شروع می‌شود.
    """

    product = await get_product(product_id)

    if not product or not product["is_active"]:
        raise ValueError("محصول وجود ندارد یا غیرفعال است.")

    now = utc_now()
    expires = now + timedelta(days=product["duration_days"])

    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO group_subscriptions (
                chat_id,
                owner_id,
                product_id,
                product_name,
                price,
                duration_days,
                features,
                started_at,
                expires_at,
                reminder_sent_for,
                is_active
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 1)
            ON CONFLICT(chat_id)
            DO UPDATE SET
                owner_id = excluded.owner_id,
                product_id = excluded.product_id,
                product_name = excluded.product_name,
                price = excluded.price,
                duration_days = excluded.duration_days,
                features = excluded.features,
                started_at = excluded.started_at,
                expires_at = excluded.expires_at,
                reminder_sent_for = NULL,
                is_active = 1
        """, (
            int(chat_id),
            int(owner_id),
            product["id"],
            product["name"],
            product["price"],
            product["duration_days"],
            json.dumps(product["features"], ensure_ascii=False),
            to_iso(now),
            to_iso(expires)
        ))

        await db.commit()


async def get_group_subscription(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("""
            SELECT
                id, chat_id, owner_id, product_id,
                product_name, price, duration_days,
                features, started_at, expires_at,
                reminder_sent_for, is_active
            FROM group_subscriptions
            WHERE chat_id = ?
        """, (int(chat_id),)) as cursor:
            row = await cursor.fetchone()

    if not row:
        return None

    return {
        "id": row[0],
        "chat_id": row[1],
        "owner_id": row[2],
        "product_id": row[3],
        "product_name": row[4],
        "price": row[5],
        "duration_days": row[6],
        "features": json.loads(row[7]),
        "started_at": row[8],
        "expires_at": row[9],
        "reminder_sent_for": row[10],
        "is_active": bool(row[11])
    }


async def get_group_subscriptions():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("""
            SELECT
                id, chat_id, owner_id, product_id,
                product_name, price, duration_days,
                features, started_at, expires_at,
                reminder_sent_for, is_active
            FROM group_subscriptions
            ORDER BY id DESC
        """) as cursor:
            rows = await cursor.fetchall()

    return [
        {
            "id": row[0],
            "chat_id": row[1],
            "owner_id": row[2],
            "product_id": row[3],
            "product_name": row[4],
            "price": row[5],
            "duration_days": row[6],
            "features": json.loads(row[7]),
            "started_at": row[8],
            "expires_at": row[9],
            "reminder_sent_for": row[10],
            "is_active": bool(row[11])
        }
        for row in rows
    ]


async def renew_group_subscription(chat_id, product_id):
    """
    تمدید از تاریخ انقضای فعلی؛
    اگر اشتراک منقضی شده باشد، از زمان فعلی شروع می‌شود.
    """

    product = await get_product(product_id)

    if not product or not product["is_active"]:
        raise ValueError("محصول وجود ندارد یا غیرفعال است.")

    subscription = await get_group_subscription(chat_id)

    if not subscription:
        raise ValueError("برای این گروه اشتراکی ثبت نشده است.")

    now = utc_now()
    old_expiry = datetime.fromisoformat(subscription["expires_at"])

    start_point = old_expiry if old_expiry > now else now
    new_expiry = start_point + timedelta(days=product["duration_days"])

    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            UPDATE group_subscriptions
            SET product_id = ?,
                product_name = ?,
                price = ?,
                duration_days = ?,
                features = ?,
                expires_at = ?,
                reminder_sent_for = NULL,
                is_active = 1
            WHERE chat_id = ?
        """, (
            product["id"],
            product["name"],
            product["price"],
            product["duration_days"],
            json.dumps(product["features"], ensure_ascii=False),
            to_iso(new_expiry),
            int(chat_id)
        ))

        await db.commit()


async def deactivate_group_subscription(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            UPDATE group_subscriptions
            SET is_active = 0
            WHERE chat_id = ?
        """, (int(chat_id),))
        await db.commit()


async def is_group_bot_enabled(chat_id: int) -> bool:
    """وضعیت فعالیت ربات در یک گروه؛ گروه ثبت‌نشده به‌صورت پیش‌فرض فعال است."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute(
            "SELECT bot_enabled FROM group_subscriptions WHERE chat_id = ?",
            (int(chat_id),)
        ) as cursor:
            row = await cursor.fetchone()
    return True if row is None else bool(row[0])


async def set_group_bot_enabled(chat_id: int, enabled: bool):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute(
            "UPDATE group_subscriptions SET bot_enabled = ? WHERE chat_id = ?",
            (1 if enabled else 0, int(chat_id))
        )
        await db.commit()
        if cursor.rowcount == 0:
            raise ValueError("برای این گروه اشتراکی ثبت نشده است.")


async def get_subscriptions_needing_reminder():
    """
    اشتراک‌هایی که بین ۷۲ تا ۹۶ ساعت تا انقضا دارند
    و هنوز برای همین تاریخ انقضا هشدار نگرفته‌اند.
    """

    now = utc_now()
    lower = now + timedelta(hours=72)
    upper = now + timedelta(hours=96)

    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("""
            SELECT chat_id, owner_id, product_name, expires_at
            FROM group_subscriptions
            WHERE is_active = 1
              AND expires_at > ?
              AND expires_at <= ?
              AND (
                    reminder_sent_for IS NULL
                    OR reminder_sent_for != expires_at
              )
        """, (
            to_iso(lower),
            to_iso(upper)
        )) as cursor:
            return await cursor.fetchall()


async def mark_subscription_reminder_sent(chat_id, expires_at):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            UPDATE group_subscriptions
            SET reminder_sent_for = ?
            WHERE chat_id = ?
              AND expires_at = ?
        """, (
            expires_at,
            int(chat_id),
            expires_at
        ))
        await db.commit()


async def expire_old_subscriptions():
    now = to_iso(utc_now())

    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            UPDATE group_subscriptions
            SET is_active = 0
            WHERE expires_at <= ?
              AND is_active = 1
        """, (now,))
        await db.commit()


# =====================================
# ADMIN USERS AND PERMISSIONS
# =====================================

ADMIN_PERMISSION_KEYS = (
    "bot_settings", "support_menu", "finance_menu", "ai_menu",
    "products_menu", "users_menu", "group_access_menu"
)

async def add_admin_user(user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO admins (user_id) VALUES (?)",
            (int(user_id),)
        )
        await db.commit()

async def remove_admin_user(user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM admins WHERE user_id = ?", (int(user_id),))
        await db.commit()

async def get_admin_users():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT user_id FROM admins ORDER BY user_id") as cur:
            return [row[0] for row in await cur.fetchall()]


async def save_admin_profile(user_id: int, full_name: str, username: str | None = None):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("UPDATE admins SET full_name = ?, username = ? WHERE user_id = ?", (full_name, username, int(user_id)))
        await db.commit()


async def get_admin_profiles():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT user_id, full_name, username FROM admins ORDER BY created_at DESC") as cursor:
            rows = await cursor.fetchall()
    return [{"user_id": row[0], "full_name": row[1], "username": row[2]} for row in rows]

async def is_admin_user(user_id: int) -> bool:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT 1 FROM admins WHERE user_id = ?", (int(user_id),)) as cur:
            return (await cur.fetchone()) is not None

async def get_admin_permissions(user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute(
            "SELECT permission_key FROM admin_permissions WHERE user_id = ? AND enabled = 1",
            (int(user_id),)
        ) as cur:
            return {row[0] for row in await cur.fetchall()}

async def set_admin_permission(user_id: int, permission_key: str, enabled: bool):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "INSERT INTO admin_permissions (user_id, permission_key, enabled) VALUES (?, ?, ?) "
            "ON CONFLICT(user_id, permission_key) DO UPDATE SET enabled = excluded.enabled",
            (int(user_id), permission_key, 1 if enabled else 0)
        )
        await db.commit()


async def add_vip_member(user_id: int, added_by: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO vip_members (user_id, added_by) VALUES (?, ?)", (int(user_id), int(added_by)))
        await db.commit()


async def remove_vip_member(user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM vip_members WHERE user_id = ?", (int(user_id),))
        await db.commit()


async def is_vip_member(user_id: int) -> bool:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT 1 FROM vip_members WHERE user_id = ?", (int(user_id),)) as cur:
            return (await cur.fetchone()) is not None


async def get_vip_members():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT user_id FROM vip_members ORDER BY created_at DESC") as cur:
            return [row[0] for row in await cur.fetchall()]


async def get_vip_count() -> int:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM vip_members") as cur:
            row = await cur.fetchone()
            return row[0]


DEFAULT_MODERATOR_PERMISSIONS = {
    "change_settings": True, "mute_members": True, "ban_members": True,
    "manage_locks": True, "manage_moderators": False,
    "manage_invite_links": False,
    "warn_members": False,
    "kick_members": False,
    "manage_call": False,
}


async def add_group_moderator(chat_id: int, user_id: int, added_by: int, duration_seconds: int | None = None):
    expires_at = int(time.time()) + duration_seconds if duration_seconds is not None else None
    moderator_type = "temporary" if expires_at else "permanent"
    permissions = json.dumps(DEFAULT_MODERATOR_PERMISSIONS, ensure_ascii=False)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""INSERT INTO group_moderators
            (chat_id, user_id, added_by, moderator_type, expires_at, permissions)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(chat_id, user_id) DO UPDATE SET added_by=excluded.added_by,
            moderator_type=excluded.moderator_type, expires_at=excluded.expires_at,
            permissions=excluded.permissions""",
            (int(chat_id), int(user_id), int(added_by), moderator_type, expires_at, permissions))
        await db.commit()


async def remove_group_moderator(chat_id: int, user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute("DELETE FROM group_moderators WHERE chat_id = ? AND user_id = ?", (int(chat_id), int(user_id)))
        await db.commit()
        return cursor.rowcount > 0


async def get_group_moderators(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_moderators WHERE chat_id = ? ORDER BY created_at DESC", (int(chat_id),)) as cur:
            rows = await cur.fetchall()
    result = []
    for row in rows:
        item = dict(row)
        try:
            item["permissions"] = json.loads(item["permissions"])
        except (TypeError, json.JSONDecodeError):
            item["permissions"] = {}
        result.append(item)
    return result


async def get_group_moderator(chat_id: int, user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""SELECT * FROM group_moderators WHERE chat_id = ? AND user_id = ?
            AND (expires_at IS NULL OR expires_at > ?)""", (int(chat_id), int(user_id), int(time.time()))) as cur:
            row = await cur.fetchone()
    if not row:
        return None
    result = dict(row)
    try:
        result["permissions"] = json.loads(result["permissions"])
    except (TypeError, json.JSONDecodeError):
        result["permissions"] = {}
    return result


async def expire_group_moderators():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cursor = await db.execute("DELETE FROM group_moderators WHERE expires_at IS NOT NULL AND expires_at <= ?", (int(time.time()),))
        await db.commit()
        return cursor.rowcount


GROUP_PERMISSION_KEYS = {
    "change_settings": "تغییر تنظیمات گروه", "manage_locks": "مدیریت قفل‌ها",
    "manage_members": "مدیریت اعضا", "mute_members": "محدودکردن اعضا",
    "ban_members": "مسدودسازی اعضا", "manage_warnings": "مدیریت اخطارها",
    "use_ai": "هوش مصنوعی", "use_fun": "امکانات سرگرمی",
    "manage_filters": "مدیریت فیلترها", "manage_antispam": "مدیریت ضداسپم", "view_security_logs": "مشاهده گزارش امنیتی", "manage_security_logs": "مدیریت گزارش امنیتی", "view_group_stats": "مشاهده آمار گروه", "manage_moderators": "مدیریت مدیران",
}

async def add_group_vip(chat_id: int, user_id: int, added_by: int, duration_seconds: int | None = None):
    expires_at = int(time.time()) + duration_seconds if duration_seconds is not None else None
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO group_vip_members (chat_id, user_id, added_by, expires_at) VALUES (?, ?, ?, ?) ON CONFLICT(chat_id, user_id) DO UPDATE SET added_by=excluded.added_by, expires_at=excluded.expires_at", (int(chat_id), int(user_id), int(added_by), expires_at))
        await db.commit()

async def remove_group_vip(chat_id: int, user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_vip_members WHERE chat_id = ? AND user_id = ?", (int(chat_id), int(user_id)))
        await db.commit()

async def get_group_vips(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT user_id, added_by, created_at, expires_at FROM group_vip_members WHERE chat_id = ? AND (expires_at IS NULL OR expires_at > ?) ORDER BY created_at DESC", (int(chat_id), int(time.time()))) as cur:
            return [{"user_id": r[0], "added_by": r[1], "created_at": r[2], "expires_at": r[3]} for r in await cur.fetchall()]

async def add_group_owner(chat_id: int, user_id: int, added_by: int, duration_seconds: int | None = None):
    expires_at = int(time.time()) + duration_seconds if duration_seconds is not None else None
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO group_owners (chat_id, user_id, added_by, expires_at) VALUES (?, ?, ?, ?) ON CONFLICT(chat_id, user_id) DO UPDATE SET added_by=excluded.added_by, expires_at=excluded.expires_at", (int(chat_id), int(user_id), int(added_by), expires_at))
        await db.commit()

async def remove_group_owner(chat_id: int, user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_owners WHERE chat_id = ? AND user_id = ?", (int(chat_id), int(user_id)))
        await db.commit()

async def get_group_owners(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT user_id, added_by, expires_at FROM group_owners WHERE chat_id = ? AND (expires_at IS NULL OR expires_at > ?) ORDER BY created_at DESC", (int(chat_id), int(time.time()))) as cur:
            return [{"user_id": r[0], "added_by": r[1], "expires_at": r[2]} for r in await cur.fetchall()]

async def expire_group_roles():
    now = int(time.time())
    async with aiosqlite.connect(DATABASE_PATH) as db:
        a = await db.execute("DELETE FROM group_owners WHERE expires_at IS NOT NULL AND expires_at <= ?", (now,))
        b = await db.execute("DELETE FROM group_vip_members WHERE expires_at IS NOT NULL AND expires_at <= ?", (now,))
        await db.commit()
        return (a.rowcount or 0) + (b.rowcount or 0)


GROUP_MODERATOR_PERMISSIONS = {
    "change_settings": "تغییر تنظیمات گروه", "manage_locks": "مدیریت قفل‌ها",
    "mute_members": "سکوت اعضا", "ban_members": "مسدود کردن اعضا",
    "manage_warnings": "مدیریت اخطارها", "manage_moderators": "مدیریت مدیران",
    "manage_filters": "مدیریت فیلترها", "use_ai": "استفاده از هوش مصنوعی",
    "manage_invite_links": "مدیریت لینک‌های دعوت",
    "warn_members": "اخطار دادن به اعضا",
    "kick_members": "اخراج اعضا",
    "manage_call": "شروع کال گروه",
    "manage_antispam": "مدیریت ضداسپم",
    "view_security_logs": "مشاهده گزارش امنیتی",
    "manage_security_logs": "مدیریت گزارش امنیتی",
    "view_group_stats": "مشاهده آمار گروه",
}

def _moderator_permissions(moderator):
    if not moderator:
        return {}
    permissions = moderator.get("permissions") or {}
    if isinstance(permissions, str):
        try:
            permissions = json.loads(permissions)
        except (TypeError, json.JSONDecodeError):
            return {}
    return permissions if isinstance(permissions, dict) else {}

async def set_group_moderator_permission(chat_id: int, user_id: int, permission: str, enabled: bool):
    if permission not in GROUP_MODERATOR_PERMISSIONS:
        raise ValueError("دسترسی نامعتبر است.")
    moderator = await get_group_moderator(chat_id, user_id)
    if not moderator:
        raise ValueError("این کاربر مدیر داخلی این گروه نیست.")
    permissions = _moderator_permissions(moderator)
    permissions[permission] = bool(enabled)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("UPDATE group_moderators SET permissions = ? WHERE chat_id = ? AND user_id = ?", (json.dumps(permissions, ensure_ascii=False), int(chat_id), int(user_id)))
        await db.commit()

async def has_group_moderator_permission(chat_id: int, user_id: int, permission: str) -> bool:
    if permission not in GROUP_MODERATOR_PERMISSIONS:
        return False
    return bool(_moderator_permissions(await get_group_moderator(chat_id, user_id)).get(permission, False))

async def get_group_moderator_permissions(chat_id: int, user_id: int) -> dict:
    permissions = _moderator_permissions(await get_group_moderator(chat_id, user_id))
    return {key: bool(permissions.get(key, False)) for key in GROUP_MODERATOR_PERMISSIONS}


async def add_group_ban(chat_id, user_id, added_by, reason=None):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO group_bans (chat_id, user_id, added_by, reason) VALUES (?, ?, ?, ?) ON CONFLICT(chat_id, user_id) DO UPDATE SET added_by=excluded.added_by, reason=excluded.reason", (chat_id, user_id, added_by, reason))
        await db.commit()

async def remove_group_ban(chat_id, user_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_bans WHERE chat_id = ? AND user_id = ?", (chat_id, user_id)); await db.commit()

async def is_group_banned(chat_id, user_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT 1 FROM group_bans WHERE chat_id = ? AND user_id = ?", (chat_id, user_id)) as cur:
            return await cur.fetchone() is not None

async def get_group_bans(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_bans WHERE chat_id = ? ORDER BY created_at DESC", (chat_id,)) as cur:
            return [dict(row) for row in await cur.fetchall()]

async def clear_group_bans(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_bans WHERE chat_id = ?", (chat_id,)); await db.commit()

async def add_group_warning(chat_id, user_id, warned_by, reason=None):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO group_warnings (chat_id, user_id, warned_by, reason) VALUES (?, ?, ?, ?)", (chat_id, user_id, warned_by, reason)); await db.commit()
    return await get_group_warning_count(chat_id, user_id)

async def get_group_warning_count(chat_id, user_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM group_warnings WHERE chat_id = ? AND user_id = ?", (chat_id, user_id)) as cur:
            return (await cur.fetchone())[0]

async def remove_one_group_warning(chat_id, user_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_warnings WHERE id = (SELECT id FROM group_warnings WHERE chat_id = ? AND user_id = ? ORDER BY id DESC LIMIT 1)", (chat_id, user_id)); await db.commit()

async def clear_user_group_warnings(chat_id, user_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_warnings WHERE chat_id = ? AND user_id = ?", (chat_id, user_id)); await db.commit()

async def get_group_warnings(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT user_id, COUNT(*) AS warning_count FROM group_warnings WHERE chat_id = ? GROUP BY user_id ORDER BY warning_count DESC", (chat_id,)) as cur:
            return [dict(row) for row in await cur.fetchall()]

async def clear_group_warnings(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_warnings WHERE chat_id = ?", (chat_id,)); await db.commit()

async def get_group_warning_settings(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("INSERT OR IGNORE INTO group_warning_settings (chat_id) VALUES (?)", (chat_id,)); await db.commit()
        async with db.execute("SELECT * FROM group_warning_settings WHERE chat_id = ?", (chat_id,)) as cur:
            return dict(await cur.fetchone())

async def set_group_warning_settings(chat_id, warning_limit=None, action=None):
    if warning_limit is not None and not 1 <= int(warning_limit) <= 100: raise ValueError("تعداد اخطار باید بین ۱ تا ۱۰۰ باشد.")
    if action is not None and action not in {"ban", "mute"}: raise ValueError("نوع مجازات نامعتبر است.")
    current = await get_group_warning_settings(chat_id)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("UPDATE group_warning_settings SET warning_limit = ?, action = ?, updated_at = CURRENT_TIMESTAMP WHERE chat_id = ?", (int(warning_limit) if warning_limit is not None else current["warning_limit"], action or current["action"], chat_id)); await db.commit()

async def add_group_mute(chat_id, user_id, muted_by, duration_seconds):
    if int(duration_seconds) <= 0: raise ValueError("مدت سکوت باید بیشتر از صفر باشد.")
    now = int(time.time())
    expires_at = now + int(duration_seconds)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO group_mutes (chat_id, user_id, muted_by, expires_at) VALUES (?, ?, ?, ?) ON CONFLICT(chat_id, user_id) DO UPDATE SET muted_by=excluded.muted_by, expires_at=excluded.expires_at", (chat_id, user_id, muted_by, expires_at)); await db.commit()
        await db.execute("INSERT INTO group_member_events (chat_id, user_id, actor_id, event_type, created_at) VALUES (?, ?, ?, 'muted', ?)", (chat_id, user_id, muted_by, now))
        await db.commit()
    return expires_at

async def remove_group_mute(chat_id, user_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_mutes WHERE chat_id = ? AND user_id = ?", (chat_id, user_id)); await db.commit()

async def get_expired_group_mutes():
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_mutes WHERE expires_at <= ?", (int(time.time()),)) as cur:
            return [dict(row) for row in await cur.fetchall()]

async def get_group_mutes(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_mutes WHERE chat_id = ? ORDER BY expires_at", (chat_id,)) as cur:
            return [dict(row) for row in await cur.fetchall()]


WORD_FILTER_PUNISHMENTS = {"delete", "warning", "ban", "mute"}

async def add_group_word_filter(chat_id: int, word: str, punishment: str, added_by: int):
    word = word.strip().casefold()
    if not word: raise ValueError("کلمه نمی‌تواند خالی باشد.")
    if punishment not in WORD_FILTER_PUNISHMENTS: raise ValueError("مجازات نامعتبر است.")
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO group_word_filters (chat_id, word, punishment, added_by) VALUES (?, ?, ?, ?) ON CONFLICT(chat_id, word) DO UPDATE SET punishment=excluded.punishment, added_by=excluded.added_by", (chat_id, word, punishment, added_by)); await db.commit()

async def remove_group_word_filter(chat_id: int, word: str):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_word_filters WHERE chat_id = ? AND word = ?", (chat_id, word.strip().casefold())); await db.commit()

async def get_group_word_filters(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_word_filters WHERE chat_id = ? ORDER BY word", (chat_id,)) as cur:
            return [dict(row) for row in await cur.fetchall()]

async def clear_group_word_filters(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_word_filters WHERE chat_id = ?", (chat_id,)); await db.commit()

async def start_group_filter_session(chat_id: int, admin_id: int, punishment: str = "delete"):
    if punishment not in WORD_FILTER_PUNISHMENTS: raise ValueError("مجازات نامعتبر است.")
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO group_filter_sessions (chat_id, admin_id, punishment) VALUES (?, ?, ?) ON CONFLICT(chat_id) DO UPDATE SET admin_id=excluded.admin_id, punishment=excluded.punishment", (chat_id, admin_id, punishment)); await db.commit()

async def get_group_filter_session(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_filter_sessions WHERE chat_id = ?", (chat_id,)) as cur:
            row = await cur.fetchone()
    return dict(row) if row else None

async def stop_group_filter_session(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_filter_sessions WHERE chat_id = ?", (chat_id,)); await db.commit()

async def get_group_member_permissions(chat_id: int, user_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT permission_key, enabled FROM group_member_permissions WHERE chat_id = ? AND user_id = ?", (int(chat_id), int(user_id))) as cur:
            return {r[0]: bool(r[1]) for r in await cur.fetchall()}

async def set_group_member_permission(chat_id: int, user_id: int, permission_key: str, enabled: bool):
    if permission_key not in GROUP_PERMISSION_KEYS:
        raise ValueError("مجوز نامعتبر است.")
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO group_member_permissions (chat_id, user_id, permission_key, enabled) VALUES (?, ?, ?, ?) ON CONFLICT(chat_id, user_id, permission_key) DO UPDATE SET enabled=excluded.enabled", (int(chat_id), int(user_id), permission_key, 1 if enabled else 0))
        await db.commit()


# =====================================
# GROUP USER STATS
# =====================================

async def record_group_user_message(chat_id, user_id, username, full_name):
    now = int(time.time())
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO group_user_stats
            (chat_id, user_id, username, full_name, message_count, first_seen_at, last_seen_at)
            VALUES (?, ?, ?, ?, 1, ?, ?)
            ON CONFLICT(chat_id, user_id) DO UPDATE SET
                username=excluded.username, full_name=excluded.full_name,
                message_count=group_user_stats.message_count + 1,
                last_seen_at=excluded.last_seen_at
        """, (chat_id, user_id, username, full_name, now, now))
        await db.commit()


async def set_group_user_joined(chat_id, user_id, username, full_name, joined_at=None):
    joined_at = joined_at or int(time.time())
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""
            INSERT INTO group_user_stats
            (chat_id, user_id, username, full_name, message_count, joined_at, first_seen_at, last_seen_at)
            VALUES (?, ?, ?, ?, 0, ?, ?, ?)
            ON CONFLICT(chat_id, user_id) DO UPDATE SET
                username=excluded.username, full_name=excluded.full_name,
                joined_at=COALESCE(group_user_stats.joined_at, excluded.joined_at)
        """, (chat_id, user_id, username, full_name, joined_at, joined_at, joined_at))
        await db.commit()


async def get_group_user_stats(chat_id, user_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_user_stats WHERE chat_id=? AND user_id=?", (chat_id, user_id)) as cur:
            row = await cur.fetchone()
    return dict(row) if row else None


async def get_group_user_rank(chat_id, user_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("""
            SELECT 1 + COUNT(*) FROM group_user_stats target
            JOIN group_user_stats other ON other.chat_id=target.chat_id
            AND other.message_count > target.message_count
            WHERE target.chat_id=? AND target.user_id=?
        """, (chat_id, user_id)) as cur:
            rank = await cur.fetchone()
        async with db.execute("SELECT 1 FROM group_user_stats WHERE chat_id=? AND user_id=?", (chat_id, user_id)) as cur:
            exists = await cur.fetchone()
    return rank[0] if rank and exists else None


# =====================================
# GROUP WELCOME SETTINGS
# =====================================

WELCOME_SETTING_KEYS = {
    "is_enabled", "welcome_text", "delay_seconds", "media_type",
    "media_file_id", "group_rules",
}


async def get_group_welcome_settings(chat_id: int) -> dict:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("INSERT OR IGNORE INTO group_welcome_settings (chat_id) VALUES (?)", (chat_id,))
        await db.commit()
        async with db.execute("SELECT * FROM group_welcome_settings WHERE chat_id=?", (chat_id,)) as cur:
            row = await cur.fetchone()
    return dict(row)


async def update_group_welcome_setting(chat_id: int, setting_key: str, value):
    if setting_key not in WELCOME_SETTING_KEYS:
        raise ValueError("تنظیم خوش‌آمدگویی نامعتبر است.")
    if setting_key == "is_enabled":
        value = int(bool(value))
    elif setting_key == "delay_seconds":
        value = int(value)
        if not 0 <= value <= 3600:
            raise ValueError("زمان باید بین صفر تا ۳۶۰۰ ثانیه باشد.")
    elif setting_key in {"welcome_text", "group_rules"} and not isinstance(value, str):
        raise ValueError("مقدار باید متن باشد.")
    elif setting_key == "media_type" and value not in {None, "photo", "video", "audio", "voice", "animation", "sticker", "video_note"}:
        raise ValueError("نوع رسانه پشتیبانی نمی‌شود.")
    elif setting_key == "media_file_id" and value is not None and not isinstance(value, str):
        raise ValueError("شناسه رسانه نامعتبر است.")
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO group_welcome_settings (chat_id) VALUES (?)", (chat_id,))
        await db.execute(f"UPDATE group_welcome_settings SET {setting_key}=?, updated_at=CURRENT_TIMESTAMP WHERE chat_id=?", (value, chat_id))
        await db.commit()


async def reset_group_welcome(chat_id: int):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""UPDATE group_welcome_settings SET welcome_text=?, delay_seconds=0,
            media_type=NULL, media_file_id=NULL, updated_at=CURRENT_TIMESTAMP WHERE chat_id=?""",
            ("سلام !mention به گروه !groupname خوش آمدی 🌹", chat_id))
        await db.commit()


async def add_security_log(chat_id, user_id, username, full_name, violation_type, punishment):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""INSERT INTO group_security_logs
            (chat_id, user_id, username, full_name, violation_type, punishment, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (chat_id, user_id, username, full_name, violation_type, punishment, int(time.time())))
        await db.commit()


async def record_group_message_event(chat_id, user_id, **content):
    day = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d")
    columns = [key for key in content if key in {"forwarded", "video", "video_note", "audio", "voice", "photo", "animation", "sticker", "animated_sticker"}]
    values = [int(bool(content[key])) for key in columns]
    names = ",".join(["chat_id", "user_id", "event_date"] + columns)
    marks = ",".join(["?"] * (3 + len(columns)))
    updates = ",".join(f"{key}=group_message_events.{key}+excluded.{key}" for key in columns)
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(f"INSERT INTO group_message_events ({names},message_count) VALUES ({marks},1) ON CONFLICT(chat_id,user_id,event_date) DO UPDATE SET message_count=group_message_events.message_count+1{',' + updates if updates else ''}", [chat_id, user_id, day, *values])
        await db.commit()


async def get_daily_group_summary(chat_id):
    day = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d")
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT COALESCE(SUM(message_count),0), COALESCE(SUM(forwarded),0), COALESCE(SUM(video),0), COALESCE(SUM(video_note),0), COALESCE(SUM(audio),0), COALESCE(SUM(voice),0), COALESCE(SUM(photo),0), COALESCE(SUM(animation),0), COALESCE(SUM(sticker),0), COALESCE(SUM(animated_sticker),0) FROM group_message_events WHERE chat_id=? AND event_date=?", (chat_id, day)) as cur:
            row = await cur.fetchone()
    return dict(zip(("messages","forwarded","video","video_note","audio","voice","photo","animation","sticker","animated_sticker"), row))


async def record_group_member_event(chat_id, user_id, event_type, actor_id=None, invite_link=None, created_at=None):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("INSERT INTO group_member_events(chat_id,user_id,actor_id,event_type,invite_link,created_at) VALUES(?,?,?,?,?,?)", (chat_id,user_id,actor_id,event_type,invite_link,int(created_at or time.time())))
        await db.commit()


async def get_daily_member_event_counts(chat_id):
    start = int(datetime.now(ZoneInfo("Asia/Tehran")).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
    async with aiosqlite.connect(DATABASE_PATH) as db:
        async with db.execute("SELECT event_type,COUNT(*) FROM group_member_events WHERE chat_id=? AND created_at>=? GROUP BY event_type", (chat_id,start)) as cur:
            return {row[0]: row[1] for row in await cur.fetchall()}

async def get_daily_member_inviter_stats(chat_id, limit=4):
    start = int(datetime.now(ZoneInfo("Asia/Tehran")).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT actor_id, COUNT(*) AS invites
            FROM group_member_events
            WHERE chat_id = ? AND event_type = 'joined'
              AND actor_id IS NOT NULL AND actor_id != user_id
              AND created_at >= ?
            GROUP BY actor_id ORDER BY invites DESC LIMIT ?
        """, (chat_id, start, limit)) as cur:
            return [dict(row) for row in await cur.fetchall()]


async def get_group_message_stats(chat_id, days=7, limit=10):
    since = (datetime.now(ZoneInfo("Asia/Tehran")) - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""SELECT user_id, SUM(message_count) AS messages
            FROM group_message_events WHERE chat_id=? AND event_date>=?
            GROUP BY user_id ORDER BY messages DESC LIMIT ?""", (chat_id, since, limit)) as cur:
            return [dict(row) for row in await cur.fetchall()]


async def get_security_logs(chat_id, since=None, user_id=None, limit=100):
    query = "SELECT * FROM group_security_logs WHERE chat_id=?"
    params = [chat_id]
    if since is not None:
        query += " AND created_at >= ?"; params.append(int(since))
    if user_id is not None:
        query += " AND user_id = ?"; params.append(int(user_id))
    query += " ORDER BY created_at DESC LIMIT ?"; params.append(int(limit))
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(query, params) as cur:
            return [dict(row) for row in await cur.fetchall()]


async def clear_security_logs(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM group_security_logs WHERE chat_id=?", (chat_id,))
        await db.commit()


# =====================================
# GROUP INVITE LINKS
# =====================================

async def save_group_invite_link(chat_id, invite_link, link_name, link_type,
                                 created_by, creator_name, expire_date=None,
                                 member_limit=None, creates_join_request=False):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("""INSERT INTO group_invite_links
            (chat_id, invite_link, link_name, link_type, created_by, creator_name,
             expire_date, member_limit, creates_join_request, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (chat_id, invite_link, link_name, link_type, created_by, creator_name,
             expire_date, member_limit, int(creates_join_request), int(time.time())))
        await db.commit()


async def get_group_invite_links(chat_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_invite_links WHERE chat_id=? AND is_revoked=0 ORDER BY created_at DESC", (chat_id,)) as cur:
            return [dict(row) for row in await cur.fetchall()]


async def get_group_invite_link(link_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM group_invite_links WHERE id=?", (link_id,)) as cur:
            row = await cur.fetchone()
    return dict(row) if row else None


async def mark_group_invite_link_revoked(link_id):
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("UPDATE group_invite_links SET is_revoked=1 WHERE id=?", (link_id,))
        await db.commit()
