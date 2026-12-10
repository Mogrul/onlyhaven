import asyncio

from onlyhaven.core.network import Network
from onlyhaven.core.onlyhaven import OnlyHaven
from onlyhaven.shared.config import Config
from onlyhaven.shared.logger import configure_logger


async def main():
    config = Config()
    logger = configure_logger(config.debug)
    network = Network(config)
    onlyhaven = OnlyHaven(network, config)

    if config.bookmarks:
        success = await network.login(config.username, config.password)

        if not success:
            return

    await onlyhaven.run()

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except KeyboardInterrupt:
        pass