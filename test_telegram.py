import asyncio

from aiogram import Bot
from aiogram.client.session.aiohttp import AiohttpSession

from config.settings import BOT_TOKEN, PROXY_URL


async def main():
    session = AiohttpSession(proxy=PROXY_URL)

    bot = Bot(
        token=BOT_TOKEN,
        session=session
    )

    try:
        info = await bot.get_me()

        print("اتصال به تلگرام موفق بود.")
        print("Bot username:", info.username)
        print("Bot ID:", info.id)

    except Exception as error:
        print("اتصال ناموفق بود.")
        print("Error type:", type(error).__name__)
        print("Error:", str(error)[:300])

    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())