from aiogram import Router, F
from aiogram.enums import ChatType, ChatMemberStatus
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from database.db import (
    get_group_message_stats,
    get_group_user_stats,
    get_group_owners,
    get_daily_group_summary,
    get_daily_member_event_counts,
    has_group_moderator_permission,
)
from datetime import datetime
from zoneinfo import ZoneInfo
import jdatetime

router = Router()


def stats_report_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 آمار های دیگر", callback_data="gpanel:stats")],
        [InlineKeyboardButton(text="❌ بستن لیست", callback_data="groupstats:close")],
    ])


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
    rows = await get_group_message_stats(message.chat.id, days=1, limit=4)
    summary = await get_daily_group_summary(message.chat.id)
    events = await get_daily_member_event_counts(message.chat.id)
    now = datetime.now(ZoneInfo("Asia/Tehran"))
    jalali = jdatetime.date.fromgregorian(date=now.date())
    weekdays = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"]
    months = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
    lines = [
        "✅ فعالیت های امروز :",
        "",
        f"▪️ {weekdays[now.weekday()]} {jalali.day} {months[jalali.month - 1]} {jalali.year}",
        f"▪️ ساعت : {now.strftime('%H:%M:%S')}",
        "",
    ]
    labels = [("کل پیام ها", "messages"), ("پیام فورواردی", "forwarded"), ("فیلم", "video"), ("فیلم سلفی", "video_note"), ("آهنگ", "audio"), ("ویس", "voice"), ("عکس", "photo"), ("گیف", "animation"), ("استیکر", "sticker"), ("استیکر متحرک", "animated_sticker")]
    lines.extend(f"▪️ {label} : {summary.get(key, 0)}" for label, key in labels)
    lines += ["", "✅ فعال ترین اعضای گروه:", ""]
    medals = ["🥇 نفر اول", "🥈 نفر دوم", "🥉 نفر سوم", "🏅 نفر چهارم"]
    for index, row in enumerate(rows, 1):
        profile = await get_group_user_stats(message.chat.id, row["user_id"])
        name = (profile or {}).get("full_name") or str(row["user_id"])
        lines.extend([f"{medals[index - 1]} : {name}", f"└─ ( {row['messages']} پیام  )", ""])
    lines += ["✅ کاربران برتر در افزودن عضو :", ""]
    lines.append("هنوز اطلاعاتی ثبت نشده است." if not events.get("joined") else f"🥇 نفر اول : ثبت‌کننده ورود\n└─ ( {events['joined']} اد )")
    lines += ["", f"▪️ اعضای وارد شده با لینک : {events.get('joined_link', 0)}", f"▪️ اعضای اد شده : {events.get('joined', 0)}", f"▪️ کل اعضای وارد شده  : {events.get('joined_link', 0) + events.get('joined', 0)}", f"▪️ اعضای اخراج شده : {events.get('kicked', 0)}", f"▪️ اعضای سکوت شده : {events.get('muted', 0)}", f"▪️ اعضای لفت داده : {events.get('left', 0)}"]
    await message.reply("\n".join(lines), reply_markup=stats_report_keyboard())


@router.callback_query(F.data == "groupstats:close")
async def close_stats_report(callback: CallbackQuery):
    if not callback.message:
        await callback.answer()
        return

    await callback.message.edit_text("✅ پنل با موفقیت بسته شد")
    await callback.answer("پنل بسته شد")
