"""تمام متن‌های قابل ویرایش ربات در این فایل نگهداری می‌شوند."""

COMMANDS = {
    "call_stats_daily": {"آمار کال", "آمارکال"},
    "call_stats_weekly": "آمار کال هفتگی",
    "call_stats_all": "آمار کال کلی",
    "user_management": "مدیریت کاربر",
}

TEXTS = {
    "call_loading": "⏳ در حال دریافت آمار کال...",
    "call_empty": "هنوز اطلاعاتی برای نمایش ثبت نشده است.",
    "user_permission_denied": "⛔ مجوز انجام این عملیات را ندارید.",
    "user_protected": "⛔ این کاربر مالک یا مدیر رسمی گروه است.",
    "operation_success": "✅ عملیات با موفقیت انجام شد.",
}


def text(key: str, default: str = "") -> str:
    return TEXTS.get(key, default)
