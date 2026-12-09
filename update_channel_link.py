import asyncio
from database.db import set_setting
import aiosqlite
from config.settings import DATABASE_PATH


async def main():
    link = input("لینک عضویت کانال را وارد کن: ").strip()

    if not link.startswith("https://t.me/"):
        print("لینک معتبر نیست.")
        return

    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            """
            UPDATE force_join_chats
            SET invite_link = ?
            WHERE id = ?
            """,
            (link, 1)
        )
        await db.commit()

    print("لینک عضویت ذخیره شد.")


if __name__ == "__main__":
    asyncio.run(main())