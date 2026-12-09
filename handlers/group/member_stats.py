from aiogram import Router
from aiogram.types import ChatMemberUpdated
from database.db import record_group_member_event

router = Router()


@router.chat_member()
async def track_member_events(event: ChatMemberUpdated):
    if event.chat.type not in {"group", "supergroup"}:
        return
    old, new = event.old_chat_member.status, event.new_chat_member.status
    user = event.new_chat_member.user
    actor_id = event.from_user.id if event.from_user else None
    event_type = None
    if old in {"left", "kicked"} and new in {"member", "restricted"}:
        event_type = "joined_link" if event.invite_link else "joined"
    elif old in {"member", "restricted", "administrator"} and new == "kicked":
        event_type = "kicked"
    elif old in {"member", "restricted", "administrator"} and new == "left":
        event_type = "left"
    if event_type:
        await record_group_member_event(event.chat.id, user.id, event_type, actor_id, event.invite_link.invite_link if event.invite_link else None)
