from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery

from config.settings import ADMIN_IDS
from database.db import is_bot_enabled, is_group_bot_enabled


class BotStatusMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = getattr(event, "from_user", None)

        # ادمین‌ها مطابق رفتار قبلی از محدودیت خاموشی عبور می‌کنند.
        if user and user.id in ADMIN_IDS:
            return await handler(event, data)

        # خاموشی سراسری ربات
        if not await is_bot_enabled():
            if isinstance(event, Message):
                await event.answer("🔴 ربات در حال حاضر خاموش است.")
            elif isinstance(event, CallbackQuery):
                await event.answer("🔴 ربات در حال حاضر خاموش است.", show_alert=True)
            return None

        # خاموشی اختصاصی فقط برای پیام‌ها و Callbackهای گروهی اعمال می‌شود.
        chat = getattr(event, "chat", None)
        if chat is None and isinstance(event, CallbackQuery) and event.message:
            chat = event.message.chat
        if chat and chat.type in {"group", "supergroup"}:
            if not await is_group_bot_enabled(chat.id):
                if isinstance(event, Message):
                    await event.answer("🔴 ربات در این گروه غیرفعال است.")
                elif isinstance(event, CallbackQuery):
                    await event.answer("🔴 ربات در این گروه غیرفعال است.", show_alert=True)
                return None

        return await handler(event, data)
