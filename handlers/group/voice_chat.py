from aiogram import Router, F, Bot
from aiogram.types import Message
from database.db import get_group_owners, get_group_moderators, get_group_moderator_permissions
from services.voice_chat import start_voice_chat

router = Router()
CALL_COMMANDS = {"شروع کال", "کال", "کال کپ", "استارت"}


async def can_start_call(bot: Bot, chat_id: int, user_id: int):
    try:
        if (await bot.get_chat_member(chat_id, user_id)).status == "creator":
            return True
    except Exception:
        pass
    if any(int(x["user_id"]) == user_id for x in await get_group_owners(chat_id)):
        return True
    if not any(int(x["user_id"]) == user_id for x in await get_group_moderators(chat_id)):
        return False
    return bool((await get_group_moderator_permissions(chat_id, user_id)).get("manage_call", False))


@router.message(F.chat.type.in_({"group", "supergroup"}), F.text)
async def voice_chat_commands(message: Message, bot: Bot):
    if (message.text or "").strip().casefold() not in CALL_COMMANDS:
        return
    if not await can_start_call(bot, message.chat.id, message.from_user.id):
        await message.reply("⛔ فقط مالک یا مدیر دارای دسترسی شروع کال می‌تواند این دستور را اجرا کند.")
        return
    status = await message.reply("⏳ در حال ایجاد کال گروه...")
    result = await start_voice_chat(message.chat.id, f"کال گروه {message.chat.title or ''}")
    await status.edit_text("🎙 کال گروه با موفقیت ایجاد شد." if result["success"] else f"⚠️ {result['message']}")
