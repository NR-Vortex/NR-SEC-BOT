import asyncio
from aiogram import Router
from aiogram.types import ChatMemberUpdated
from services.welcome import send_welcome

router = Router()


@router.chat_member()
async def welcome_new_member(event: ChatMemberUpdated, bot):
    if event.chat.type not in {"group", "supergroup"}:
        return
    if event.old_chat_member.status not in {"left", "kicked"}:
        return
    if event.new_chat_member.status not in {"member", "restricted"}:
        return
    if not event.invite_link or event.new_chat_member.user.is_bot:
        return
    asyncio.create_task(send_welcome(bot, event.chat.id, event.new_chat_member.user, event.chat))
