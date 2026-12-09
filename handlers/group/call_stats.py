import logging
from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message
from database.call_stats import get_call_leaderboard, get_group_call_summary, format_duration
from locales.fa.messages import COMMANDS

router = Router()
logger = logging.getLogger(__name__)

def fa_number(value):
    return str(value).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))

def build_report(title, summary, rows):
    lines = [f"📊 {title}", "", "📞 خلاصه کال‌ها",
             f"▪️ تعداد کاربران: {fa_number(summary['users'])}",
             f"▪️ تعداد کال‌ها: {fa_number(summary['calls'])}",
             f"▪️ مجموع زمان حضور: {format_duration(summary['seconds'])}", "",
             "🏆 رتبه‌بندی کاربران"]
    if not rows:
        lines.append("هنوز اطلاعاتی برای نمایش ثبت نشده است.")
    else:
        for row in rows:
            lines.append(f"{fa_number(row['rank'])}. کاربر: {row['user_id']}\n   ⏱ حضور: {format_duration(row['seconds'])}\n   📞 تعداد کال: {fa_number(row['calls'])}")
            lines.append(f"   📅 روزهای حضور: {fa_number(row['days'])}")
    return "\n".join(lines)

async def send_call_report(message, period, title):
    try:
        summary = await get_group_call_summary(message.chat.id, period)
        rows = await get_call_leaderboard(message.chat.id, period, 30)
        await message.reply(build_report(title, summary, rows))
    except Exception:
        logger.exception("Call stats report failed")
        await message.reply("❌ هنگام دریافت آمار کال خطایی رخ داد. گزارش خطا در ترمینال ثبت شد.")

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text.in_(COMMANDS["call_stats_daily"]))
async def daily_call_stats(message: Message):
    await send_call_report(message, "daily", "آمار روزانه کال")

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == COMMANDS["call_stats_weekly"])
async def weekly_call_stats(message: Message):
    await send_call_report(message, "weekly", "آمار هفتگی کال")

@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == COMMANDS["call_stats_all"])
async def all_call_stats(message: Message):
    await send_call_report(message, "all", "آمار کلی کال")
