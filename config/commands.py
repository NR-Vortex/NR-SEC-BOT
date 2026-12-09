import re
from typing import Optional

COMMANDS = {
    "general": {"start": ["/start", "شروع"], "date": ["تاریخ"], "fal": ["فال", "فال حافظ"], "help": ["راهنما"], "panel": ["پنل", "panel"]},
    "group_management": {"user_panel": ["مدیریت کاربر"], "id": ["آیدی", "ایدی"], "ban": ["بن"], "unban": ["حذف بن"], "kick": ["اخراج"], "mute": ["سکوت"], "unmute": ["حذف سکوت"], "warn": ["اخطار"], "unwarn": ["حذف اخطار"], "warnings": ["اخطارها"]},
    "roles": {"set_moderator": ["تنظیم مدیر"], "remove_moderator": ["حذف مدیر"], "moderators": ["لیست مدیران"], "set_owner": ["تنظیم مالک"], "remove_owner": ["حذف مالک"], "owners": ["لیست مالکین"], "set_vip": ["تنظیم ویژه"], "remove_vip": ["حذف ویژه"], "vips": ["لیست ویژه"]},
    "security": {"lock": ["قفل"], "unlock": ["بازکردن", "باز کردن"], "filter": ["فیلتر"], "filter_list": ["لیست فیلتر"], "clear_filter": ["پاکسازی فیلتر"], "call": ["شروع کال", "کال", "کال کپ", "استارت"]},
    "statistics": {"group": ["آمار", "امار"], "call": ["آمار کال", "آمارکال"], "call_weekly": ["آمار کال هفتگی"], "call_all": ["آمار کال کلی"]},
    "admin": {"admin": ["افزودن ادمین", "حذف ادمین"], "products": ["محصولات"], "support": ["پشتیبانی"], "settings": ["تنظیمات"]},
}

def normalize_text(text: str) -> str:
    text = (text or "").strip().lower().replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    return re.sub(r"\s+", " ", text)

def aliases(section: str, name: str) -> set:
    return {normalize_text(x) for x in COMMANDS.get(section, {}).get(name, [])}

def all_commands() -> set:
    return {normalize_text(x) for section in COMMANDS.values() for values in section.values() for x in values}

def find_command(text: str):
    value = normalize_text(text); matches = []
    for section, commands in COMMANDS.items():
        for name, values in commands.items():
            for alias in values:
                if value == normalize_text(alias): matches.append((len(alias), section, name))
    if not matches: return None
    _, section, name = max(matches)
    return section, name

def get_command(text: str, section: Optional[str] = None):
    result = find_command(text)
    return result[1] if result and (not section or result[0] == section) else None

def validate_commands():
    seen, conflicts = {}, []
    for section, commands in COMMANDS.items():
        for name, values in commands.items():
            for alias in values:
                key = normalize_text(alias)
                if key in seen and seen[key] != (section, name):
                    conflicts.append({"alias": alias, "first": seen[key], "second": (section, name)})
                else: seen[key] = (section, name)
    return conflicts
