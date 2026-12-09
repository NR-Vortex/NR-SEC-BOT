from aiogram import Router, F
from aiogram.enums import ChatType
from aiogram.types import Message
from utils.date_info import get_date_info

router = Router()


@router.message(F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}), F.text == "تاریخ")
async def date_command(message: Message):
    await message.reply(get_date_info())
