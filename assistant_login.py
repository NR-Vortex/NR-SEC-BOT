import asyncio
from telethon import TelegramClient
from config.settings import API_ID, API_HASH, ASSISTANT_SESSION


async def main():
    if not API_ID or not API_HASH:
        raise RuntimeError("API_ID و API_HASH را در .env تنظیم کنید.")
    client = TelegramClient(ASSISTANT_SESSION, API_ID, API_HASH)
    await client.start()
    me = await client.get_me()
    print("ورود موفقیت‌آمیز بود")
    print("نام:", me.first_name)
    print("آیدی:", me.id)
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
