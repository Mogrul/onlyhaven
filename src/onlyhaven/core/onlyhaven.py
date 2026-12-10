import asyncio
import logging

from onlyhaven.core.database import Database
from onlyhaven.core.network import Network
from onlyhaven.shared.config import Config
from onlyhaven.shared.models import Creator, Post, Attachment, DM
from onlyhaven.shared.util import format_bytes, format_duration


class OnlyHaven:
    def __init__(self, network: Network, config: Config, database: Database):
        self._logger = logging.getLogger("onlyhaven")
        self._network = network
        self._config = config
        self._database = database

    async def run(self):
        creators = {}

        if self._config.bookmarks:
            creators.update(await self._network.get_bookmarks())

        for creator_id, service in self._config.parsed_urls:
            creator = await self._network.get_creator(creator_id, service)

            if creator:
                creators[creator.id] = creator

        for creator in creators.values():
            await self._database.add_creator(creator)
            await self._handle_creator(creator)
            return

    async def _handle_creator(self, creator: Creator):
        self._logger.info(f"fetching content for {creator.name}: {creator.url}")

        posts = await self._network.get_posts(creator)
        self._logger.info(f"found {len(posts)} posts")

        dms = await self._network.get_dms(creator)
        self._logger.info(f"found {len(dms)} DMs")

        data_store: dict[str, DM | Post] = {}
        data_store.update(posts)
        data_store.update(dms)

        tasks = []
        tasks.extend(
            asyncio.create_task(self._download_attachment(attachment, creator, parent_id=post.id))
            for post in posts.values()
            for attachment in post.attachments
        )
        tasks.extend(
            asyncio.create_task(self._download_attachment(attachment, creator, parent_id=dm.id))
            for dm in dms.values()
            for attachment in dm.attachments
        )

        total_downloaded_bytes = 0
        total_downloaded = 0
        async for task in asyncio.as_completed(tasks):
            result = await task

            if isinstance(result, Exception):
                self._logger.error(result)
                continue

            if not result:
                continue

            parent_id, attachment, downloaded_bytes, time_taken = result

            if not (parent := data_store.get(parent_id)):
                continue

            if downloaded_bytes <= 0 or time_taken <= 0:
                continue

            await self._on_download_complete(
                attachment=attachment,
                creator=creator,
                downloaded_bytes=downloaded_bytes,
                time_taken=time_taken,
                post=(
                    parent if isinstance(parent, Post)
                    else None
                ),
                dm=(
                    parent if isinstance(parent, DM)
                    else None
                ),
            )

            total_downloaded_bytes += downloaded_bytes
            total_downloaded += 1

        self._logger.info(
            f"{format_bytes(total_downloaded_bytes):<10} ┃ "
            f"{total_downloaded:<5} files ┃ "
            f"{creator.name} ┃ {creator.url}"
        )

    async def _download_attachment(
            self,
            attachment: Attachment,
            creator: Creator,
            parent_id: str,
    ) -> tuple[str, Attachment, int, float | int]:
        downloaded_bytes, time_taken = await self._network.download(creator, attachment)
        return parent_id, attachment, downloaded_bytes, time_taken

    async def _on_download_complete(
            self,
            attachment: Attachment,
            creator: Creator,
            downloaded_bytes: int,
            time_taken: int | float,
            post: Post | None = None,
            dm: DM | None = None,
    ) -> None:
        parent = post if post else dm

        if parent is None:
            return

        self._logger.info(
            f"{format_bytes(downloaded_bytes):<10} ┃ "
            f"{format_duration(time_taken):<10} ┃ "
            f"{attachment.path.parent.name}/{attachment.path.name} ┃ "
            f"{parent.url}"
        )

        if post:
            await self._database.add_post(post, creator.id)

        if dm:
            await self._database.add_dm(dm, creator.id)

        await self._database.add_download(
            attachment=attachment,
            size=downloaded_bytes,
            time_taken=time_taken,
            post_id=post.id if post else None,
            dm_id=dm.id if dm else None
        )