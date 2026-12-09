from aiogram import Router, F
from aiogram.types import Message
from aiogram.enums import ChatType

router = Router()

HELP_TEXTS = {
    "راهنما": "🛡 راهنمای NR SEC BOT\n\n🔐 قفل لینک\n🔓 بازکردن لینک\n⚠️ اخطار\n🔇 سکوت\n🚷 اخراج\n📊 آمار\n⚙️ تنظیمات",
    "قفل لینک": "🔒 راهنمای قفل لینک\n\nفعال‌سازی: قفل لینک\nغیرفعال‌سازی: بازکردن لینک",
    "اخطار": "⚠️ برای اخطار دادن، روی پیام عضو ریپلای کنید و بنویسید:\nاخطار",
    "سکوت": "🔇 برای سکوت عضو، روی پیام او ریپلای کنید و بنویسید:\nسکوت\n\nرفع محدودیت: رفع سکوت",
    "رفع سکوت": "🔊 برای رفع سکوت عضو، روی پیام او ریپلای کنید و بنویسید:\nرفع سکوت",
    "اخراج": "🚷 برای اخراج عضو، روی پیام او ریپلای کنید و بنویسید:\nاخراج",
    "رفع بن": "✅ برای رفع مسدودی عضو:\nرفع بن",
    "آمار": "📊 نمایش آمار گروه:\nآمار",
    "تنظیمات": "⚙️ مشاهده تنظیمات گروه:\nتنظیمات",
}

def normalize_help_text(text: str) -> str:
    return " ".join((text or "").strip().lower().replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ").split())

HELP_COMMANDS = {normalize_help_text(key): value for key, value in HELP_TEXTS.items()}

@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.text.func(lambda text: normalize_help_text(text) in HELP_COMMANDS),
)
async def group_help(message: Message):
    if not message.from_user:
        return
    try:
        member = await message.bot.get_chat_member(message.chat.id, message.from_user.id)
        if member.status not in {"creator", "administrator"}:
            return
    except Exception:
        return
    await message.reply(HELP_COMMANDS[normalize_help_text(message.text or "")])
