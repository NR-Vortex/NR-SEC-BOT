
import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.session.aiohttp import AiohttpSession

from config.settings import BOT_TOKEN, PROXY_URL, BOT_VERSION
from database.db import init_db, init_ai_keys_db, init_group_locks_db

from handlers.start import router as start_router
from handlers.admin import router as admin_router
from handlers.admin.force_join import router as force_join_router

from middlewares.bot_status import BotStatusMiddleware
from middlewares.group_stats import GroupStatsMiddleware

from handlers.support import router as support_router
from handlers.group.exit import (
    router as group_exit_router,
    trial_expiration_worker
)
from handlers.group.ai import router as group_ai_router
from handlers.group.help import router as group_help_router
from handlers.group.panel import router as group_panel_router
from handlers.group.locks import router as group_locks_router
from handlers.group.vip import router as group_vip_router
from handlers.group.roles import router as group_roles_router
from handlers.group.moderators import router as moderators_router
from handlers.group.welcome import router as welcome_router
from handlers.group.invite_links import router as invite_links_router
from handlers.group.moderation import router as moderation_router
from handlers.group.word_filter import router as word_filter_router
from handlers.group.stats import router as group_stats_router
from handlers.group.date import router as group_date_router
from handlers.group.hafez import router as hafez_router
from handlers.group.user_management import router as user_management_router
from handlers.group.voice_chat import router as voice_chat_router
from handlers.group.call_stats import router as call_stats_router
from handlers.group.member_stats import router as member_stats_router
from database.call_stats import init_call_stats
from handlers.group.user_info import router as user_info_router
from services.moderator_expiration import moderator_expiration_worker
from services.voice_chat import start_assistant_tracker

from filters.command_aliases import CommandAliasMiddleware


async def main():
    session = AiohttpSession(proxy=PROXY_URL) if PROXY_URL else None

    bot = Bot(
        token=BOT_TOKEN,
        session=session
    )

    dp = Dispatcher()
    dp.include_router(call_stats_router)
    dp.include_router(member_stats_router)

    # ثبت Middlewareها
    dp.message.middleware(BotStatusMiddleware())
    dp.message.middleware(CommandAliasMiddleware())
    dp.message.middleware(GroupStatsMiddleware())
    dp.callback_query.middleware(BotStatusMiddleware())

    # راه‌اندازی دیتابیس
    await init_db()
    await init_ai_keys_db()
    await init_group_locks_db()
    await init_call_stats()
    await start_assistant_tracker()
    asyncio.create_task(moderator_expiration_worker())

    # اجرای پردازشگر انقضای اشتراک
    asyncio.create_task(trial_expiration_worker(bot))

    # ثبت Routerها
    dp.include_router(start_router)
    dp.include_router(admin_router)
    dp.include_router(force_join_router)
    dp.include_router(support_router)
    dp.include_router(group_panel_router)
    dp.include_router(group_help_router)
    dp.include_router(group_vip_router)
    dp.include_router(group_roles_router)
    dp.include_router(moderators_router)
    dp.include_router(welcome_router)
    dp.include_router(invite_links_router)
    dp.include_router(moderation_router)
    dp.include_router(group_date_router)
    dp.include_router(hafez_router)
    dp.include_router(user_management_router)
    dp.include_router(voice_chat_router)
    dp.include_router(group_stats_router)
    dp.include_router(word_filter_router)
    dp.include_router(user_info_router)
    dp.include_router(group_ai_router)
    dp.include_router(group_locks_router)
    dp.include_router(group_exit_router)

    print(f"NR SEC BOT IS RUNNING... v{BOT_VERSION}")

    try:
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types()
        )
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
