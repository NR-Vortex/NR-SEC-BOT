from aiogram import Router, F
from aiogram.enums import ChatType, ChatMemberStatus
from aiogram.types import Message
from database.db import get_group_message_stats, get_group_user_stats, get_group_owners, get_daily_group_summary, has_group_moderator_permission
from datetime import datetime
from zoneinfo import ZoneInfo
import jdatetime

router = Router()


async def can_view_stats(message):
    if not message.from_user:
        return False
    try:
        if (await message.bot.get_chat_member(message.chat.id, message.from_user.id)).status in {ChatMemberStatus.CREATOR, ChatMemberStatus.ADMINISTRATOR}:
            return True
    except Exception:
        pass
    if any(int(x["user_id"]) == message.from_user.id for x in await get_group_owners(message.chat.id)):
        return True
    return await has_group_moderator_permission(message.chat.id, message.from_user.id, "view_group_stats")


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.text.casefold().in_({"آمار", "امار"}),
)
async def group_stats(message: Message):
    if not await can_view_stats(message):
        return
    rows = await get_group_message_stats(message.chat.id, days=1)
    summary = await get_daily_group_summary(message.chat.id)
    now = datetime.now(ZoneInfo("Asia/Tehran")); jalali = jdatetime.date.fromgregorian(date=now.date())
    lines = ["📊 آمار روزانه گروه\n", "✅ فعالیت‌های امروز", f"▪️ {jalali.strftime('%A')} {jalali.day} {jalali.strftime('%B')} {jalali.year}", f"▪️ ساعت: {now.strftime('%H:%M:%S')}", "", "آمار پیام‌ها"]
    labels = [("کل پیام‌ها", "messages"), ("پیام فورواردی", "forwarded"), ("فیلم", "video"), ("فیلم سلفی", "video_note"), ("آهنگ", "audio"), ("ویس", "voice"), ("عکس", "photo"), ("گیف", "animation"), ("استیکر", "sticker"), ("استیکر متحرک", "animated_sticker")]
    lines.extend(f"- {label}: {summary[key]}" for label, key in labels)
    lines += ["", "✅ فعال‌ترین اعضای گروه"]
    for index, row in enumerate(rows[:10], 1):
        profile = await get_group_user_stats(message.chat.id, row["user_id"])
        name = (profile or {}).get("full_name") or str(row["user_id"])
        lines.append(f"{index}. {name} — {row['messages']:,} پیام")
    await message.reply("\n".join(lines))
