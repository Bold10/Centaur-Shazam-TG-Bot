import asyncio
from . import db
from .bot import bot, dp


async def main():
    db.init()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
