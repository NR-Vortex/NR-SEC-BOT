"""مرجع مرکزی همه امکانات و دستورات قابل ویرایش ربات."""
COMMANDS = {
    "general": {"start": ["/start", "شروع"], "date": ["تاریخ"], "fal": ["فال", "فال حافظ"], "help": ["راهنما"], "panel": ["پنل", "panel"]},
    "group_management": {"user_panel": ["مدیریت کاربر"], "id": ["آیدی", "ایدی"], "ban": ["بن"], "unban": ["حذف بن"], "kick": ["اخراج"], "mute": ["سکوت"], "unmute": ["حذف سکوت"], "warn": ["اخطار"], "unwarn": ["حذف اخطار"], "warnings": ["اخطارها"]},
    "roles": {"set_moderator": ["تنظیم مدیر"], "remove_moderator": ["حذف مدیر"], "moderators": ["لیست مدیران"], "set_owner": ["تنظیم مالک"], "remove_owner": ["حذف مالک"], "owners": ["لیست مالکین"], "set_vip": ["تنظیم ویژه"], "remove_vip": ["حذف ویژه"], "vips": ["لیست ویژه"]},
    "security": {"lock": ["قفل"], "unlock": ["بازکردن", "باز کردن"], "filter": ["فیلتر"], "filter_list": ["لیست فیلتر"], "clear_filter": ["پاکسازی فیلتر"], "call": ["شروع کال", "کال", "کال کپ", "استارت"]},
    "statistics": {"group": ["آمار"], "call": ["آمار کال", "آمارکال"], "call_weekly": ["آمار کال هفتگی"], "call_all": ["آمار کال کلی"]},
    "admin": {"admin": ["افزودن ادمین", "حذف ادمین"], "products": ["محصولات"], "support": ["پشتیبانی"], "settings": ["تنظیمات"]},
}

def aliases(section, name):
    return set(COMMANDS.get(section, {}).get(name, []))

def all_commands():
    return {item for section in COMMANDS.values() for values in section.values() for item in values}
