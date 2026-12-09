import asyncio
import logging

from database.db import expire_group_moderators, expire_group_roles

logger = logging.getLogger(__name__)

async def moderator_expiration_worker():
    while True:
        try:
            removed = await expire_group_moderators() + await expire_group_roles()
            if removed:
                logger.info("%s temporary group moderators expired.", removed)
        except Exception:
            logger.exception("Moderator expiration worker error")
        await asyncio.sleep(30)
