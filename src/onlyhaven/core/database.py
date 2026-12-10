import asyncio
import logging
from datetime import datetime

import aiosqlite

from onlyhaven.shared.config import Config
from onlyhaven.shared.models import Creator, Post, DM, Attachment


class Database:
    def __init__(self, config: Config):
        self._logger = logging.getLogger("database")
        self._config = config
        self._connection = None
        self._lock = asyncio.Lock()

        self._creator_ids = set()
        self._post_ids = set()
        self._dm_ids = set()

    async def connect(self):
        if self._connection:
            return

        connection = await aiosqlite.connect(self._config.database_file)
        connection.row_factory = aiosqlite.Row
        await connection.execute("PRAGMA foreign_keys=ON")
        await connection.execute("PRAGMA journal_mode=WAL")

        self._connection = connection
        await self._add_tables()
        await self._load_cache()

    async def close(self):
        if not self._connection:
            return

        await self._connection.close()

    async def _load_cache(self) -> None:
        async def get_ids(table: str) -> set[str]:
            ids = set()

            async with self._lock:
                cursor = await self._connection.execute(f"SELECT id from {table}")
                rows = await cursor.fetchall()

                for row in rows:
                    ids.add(row["id"])

            return ids

        if not self._connection:
            return

        self._creator_ids = await get_ids("creators")
        self._post_ids = await get_ids("posts")
        self._dm_ids = await get_ids("dms")

        self._logger.debug(
            f"loaded {len(self._creator_ids)} creator ids, "
            f"{len(self._post_ids)} post ids, "
            f"{len(self._dm_ids)} dm ids to cache"
        )

    async def _add_tables(self) -> None:
        if not self._connection:
            return

        script = """
            CREATE TABLE IF NOT EXISTS creators (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                display_name TEXT,
                service TEXT NOT NULL,
                indexed TEXT NOT NULL,
                updated TEXT NOT NULL,
                content_updated TEXT NOT NULL,
                bookmarked INTEGER DEFAULT 0,
                post_count INTEGER DEFAULT 0,
                video_count INTEGER DEFAULT 0,
                gender TEXT NOT NULL,
                url TEXT NOT NULL
            );
                
            CREATE TABLE IF NOT EXISTS posts (
                id TEXT PRIMARY KEY,
                creator_id TEXT NOT NULL REFERENCES creators(id)
                    ON DELETE CASCADE,
                title TEXT,
                caption TEXT,
                added TEXT NOT NULL,
                published TEXT NOT NULL,
                bookmarked INTEGER DEFAULT 0,
                url TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS dms (
                id TEXT PRIMARY KEY,
                creator_id TEXT NOT NULL REFERENCES creators(id)
                    ON DELETE CASCADE,
                bookmarked INTEGER DEFAULT 0,
                url TEXT NOT NULL
            );
            
            CREATE TABLE IF NOT EXISTS downloads (
                id TEXT PRIMARY KEY,
                post_id TEXT REFERENCES posts(id)
                    ON DELETE CASCADE,
                dm_id TEXT REFERENCES dms(id)
                    ON DELETE CASCADE,
                size INTEGER DEFAULT 0,
                time_taken REAL DEFAULT 0,
                path TEXT NOT NULL,
                path_updated TEXT NOT NULL,
                url TEXT NOT NULL
            );
        """

        await self._connection.executescript(script)
        await self._connection.commit()

    async def add_creator(self, creator: Creator) -> None:
        if not self._connection:
            return

        query = """
            INSERT INTO creators (
                id,
                name,
                display_name,
                service,
                indexed,
                updated,
                content_updated,
                bookmarked,
                post_count,
                video_count,
                gender,
                url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                display_name = EXCLUDED.display_name,
                updated = EXCLUDED.updated,
                content_updated = EXCLUDED.content_updated,
                bookmarked = EXCLUDED.bookmarked,
                post_count = EXCLUDED.post_count,
                video_count = EXCLUDED.video_count
        """

        async with self._lock:
            await self._connection.execute(query, (
                creator.id,
                creator.name,
                creator.display_name,
                creator.service,
                creator.indexed.isoformat(),
                creator.updated.isoformat(),
                creator.content_updated.isoformat(),
                creator.bookmarked,
                creator.post_count,
                creator.video_count,
                creator.gender,
                creator.url
            ))
            await self._connection.commit()
            self._creator_ids.add(creator.id)

    async def add_post(self, post: Post, creator_id: str) -> None:
        if not self._connection:
            return

        if creator_id not in self._creator_ids:
            self._logger.error(f"tried to add post {post.id} but creator {creator_id} not in table")
            return

        query = """
            INSERT INTO posts (
                id,
                creator_id,
                title,
                caption,
                added,
                published,
                bookmarked,
                url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                title = EXCLUDED.title,
                caption = EXCLUDED.caption
        """

        async with self._lock:
            await self._connection.execute(query, (
                post.id,
                creator_id,
                post.title,
                post.caption,
                post.added.isoformat(),
                post.published.isoformat(),
                post.bookmarked,
                post.url
            ))
            await self._connection.commit()
            self._post_ids.add(post.id)

    async def add_dm(self, dm: DM, creator_id: str) -> None:
        if not self._connection:
            return

        if creator_id not in self._creator_ids:
            self._logger.error(f"tried to add dm {dm.id} but creator {creator_id} not in table")
            return

        query = """
            INSERT INTO dms (
                id,
                creator_id,
                bookmarked,
                url
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                bookmarked = EXCLUDED.bookmarked
        """

        async with self._lock:
            await self._connection.execute(query, (
                dm.id,
                creator_id,
                dm.bookmarked,
                dm.url
            ))
            await self._connection.commit()
            self._dm_ids.add(dm.id)

    async def add_download(
            self,
            attachment: Attachment,
            size: int,
            time_taken: float | int,
            post_id: str | None = None,
            dm_id: str | None = None,
    ) -> None:
        if not self._connection:
            return

        if post_id and post_id not in self._post_ids:
            self._logger.error(f"tried to add download {attachment.id} but post {post_id} does not in table")
            return

        if dm_id and dm_id not in self._dm_ids:
            self._logger.error(f"tried to add download {attachment.id} but dm {dm_id} does not in table")
            return

        query = """
            INSERT INTO downloads (
                id,
                post_id,
                dm_id,
                size,
                time_taken,
                path,
                path_updated,
                url
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                size = EXCLUDED.size,
                time_taken = EXCLUDED.time_taken,
                url = EXCLUDED.url,
                path = excluded.path,
                path_updated = excluded.path_updated
        """

        async with self._lock:
            await self._connection.execute(query, (
                attachment.id,
                post_id,
                dm_id,
                size,
                time_taken,
                attachment.path.as_posix(),
                datetime.fromtimestamp(attachment.path.stat().st_mtime).isoformat(),
                attachment.url
            ))
            await self._connection.commit()