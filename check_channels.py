import asyncio
from database.db import init_db, get_force_join_chats


async def main():
    await init_db()

    chats = await get_force_join_chats()

    if not chats:
        print("هیچ کانالی ثبت نشده است.")
        return

    for chat in chats:
        print("--------------------")
        print("ID:", chat[0])
        print("Chat ID:", chat[1])
        print("Title:", chat[2])
        print("Type:", chat[3])
        print("Invite link:", chat[4])


if __name__ == "__main__":
    asyncio.run(main())