import logging
from telethon import events, types
from database.call_stats import user_joined_call, user_left_call, end_call, get_call_chat_id

logger = logging.getLogger(__name__)
_CALL_VERSIONS = {}
_TRACKER_STARTED = False


def _user_id(participant):
    peer = getattr(participant, "peer", None)
    return peer.user_id if isinstance(peer, types.PeerUser) else None


async def _participants(update):
    call_id = int(update.call.id)
    chat_id = await get_call_chat_id(call_id)
    if chat_id is None:
        return
    version = int(getattr(update, "version", 0))
    if call_id in _CALL_VERSIONS and version <= _CALL_VERSIONS[call_id]:
        return
    _CALL_VERSIONS[call_id] = version
    for participant in update.participants:
        user_id = _user_id(participant)
        if user_id is None:
            continue
        date = getattr(participant, "date", None)
        try:
            if getattr(participant, "left", False):
                await user_left_call(chat_id, user_id, call_id, date)
            elif getattr(participant, "just_joined", False) or getattr(participant, "versioned", False):
                await user_joined_call(chat_id, user_id, call_id, date)
        except Exception:
            logger.exception("Call participant tracking failed")


async def _call_update(update):
    call = getattr(update, "call", None)
    if isinstance(call, types.GroupCallDiscarded):
        chat_id = await get_call_chat_id(int(call.id))
        if chat_id is not None:
            await end_call(chat_id, int(call.id))
        _CALL_VERSIONS.pop(int(call.id), None)


def setup_call_tracker(client):
    global _TRACKER_STARTED
    if _TRACKER_STARTED:
        return
    client.add_event_handler(_participants, events.Raw(types=types.UpdateGroupCallParticipants))
    client.add_event_handler(_call_update, events.Raw(types=types.UpdateGroupCall))
    _TRACKER_STARTED = True
    logger.info("Call tracker فعال شد.")
