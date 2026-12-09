
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def force_join_menu():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="➕ افزودن کانال یا گروه",
                    callback_data="fj_add"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📋 لیست کانال‌ها و گروه‌ها",
                    callback_data="fj_list"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔄 فعال / غیرفعال کردن",
                    callback_data="fj_toggle"
                )
            ],
            [
                InlineKeyboardButton(
                    text="📝 تنظیم متن پیام عضویت",
                    callback_data="fj_text"
                )
            ],
            [
                InlineKeyboardButton(
                    text="🔙 بازگشت",
                    callback_data="bot_settings"
                )
            ]
        ]
    )
