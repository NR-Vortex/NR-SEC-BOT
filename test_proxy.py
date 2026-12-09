import asyncio
import os

from dotenv import load_dotenv
from aiohttp import ClientSession
from aiohttp_socks import ProxyConnector

load_dotenv()

PROXY_URL = os.getenv("PROXY_URL")


async def main():
    if not PROXY_URL:
        print("PROXY_URL NOT FOUND")
        return

    connector = ProxyConnector.from_url(
        PROXY_URL,
        rdns=True
    )

    try:
        async with ClientSession(connector=connector) as session:
            async with session.get(
                "https://api.telegram.org",
                timeout=20
            ) as response:
                print("PROXY CONNECTION OK")
                print("HTTP STATUS:", response.status)

    except Exception as error:
        print("PROXY CONNECTION FAILED")
        print(type(error).__name__)
        print(str(error))


if __name__ == "__main__":
    asyncio.run(main())