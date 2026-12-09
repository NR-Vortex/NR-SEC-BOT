from aiogram import BaseMiddleware
from aiogram.types import Message

from database.db import record_group_user_message
from database.db import record_group_message_event


class GroupStatsMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        if isinstance(event, Message) and event.chat.type in {"group", "supergroup"} and event.from_user:
            try:
                await record_group_user_message(
                    event.chat.id,
                    event.from_user.id,
                    event.from_user.username,
                    event.from_user.full_name,
                )
                await record_group_message_event(
                    event.chat.id, event.from_user.id,
                    forwarded=bool(getattr(event, "forward_origin", None)),
                    video=bool(event.video), video_note=bool(event.video_note),
                    audio=bool(event.audio), voice=bool(event.voice),
                    photo=bool(event.photo), animation=bool(event.animation),
                    sticker=bool(event.sticker),
                    animated_sticker=bool(event.sticker and (event.sticker.is_animated or event.sticker.is_video)),
                )
            except Exception:
                pass
        return await handler(event, data)
