import asyncio

from onlyhaven.core.database import Database
from onlyhaven.core.network import Network
from onlyhaven.core.onlyhaven import OnlyHaven
from onlyhaven.shared.config import Config
from onlyhaven.shared.logger import configure_logger


async def main():
    config = Config()
    logger = configure_logger(config.debug)
    network = Network(config)
    database = Database(config)
    onlyhaven = OnlyHaven(network, config, database)

    try:
        if config.bookmarks:
            success = await network.login(config.username, config.password)

            if not success:
                return

        if config.metadata:
            await database.connect()

        await onlyhaven.run()

    finally:
        await database.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        pass