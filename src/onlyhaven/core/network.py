import asyncio
import logging
import time
from datetime import datetime
from http.cookiejar import MozillaCookieJar
from json import JSONDecodeError
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import cast
from urllib.parse import urlparse

import httpx

from onlyhaven.shared.config import Config
from onlyhaven.shared.models import Creator, Attachment, Post, DM
from onlyhaven.shared.util import get_file_id, get_file_path, normalise_string


class Network:
    def __init__(self, config: Config):
        self._logger = logging.getLogger("network")
        self._client = httpx.AsyncClient()
        self._config = config
        self._semaphore = asyncio.Semaphore(10)

        self._rate_limit_sleep = 0.5
        self._base_url = "https://cum.st"
        self._api_url = self._base_url + "/api/v1"
        self._parsed = urlparse(self._base_url)

    async def login(self, username: str, password: str) -> bool:
        response = await self._post(
            url=self._base_url + "/api/auth/sign-in/username",
            json={
                "username": username,
                "password": password,
            }
        )

        if not response:
            self._logger.error(f"failed to login to {self._base_url} as {username}")
            return False

        jar = cast(MozillaCookieJar, self._client.cookies.jar)
        for cookie in jar:
            if (cookie.domain == self._parsed.hostname
                and cookie.name == "__Secure-oh.session_token"):
                self._logger.info(f"logged in to {self._base_url} as {username}")
                return True

        self._logger.error(f"failed to login to {self._base_url} as {username}")
        return False

    async def get_bookmarks(self) -> dict[str, Creator]:
        bookmark_datas = await self._step_items(
            url=self._api_url + "/creators",
            params={
                "sort": "updated",
                "scope": "bookmarks",
            },
            key="creators",
        )
        creators = {}

        for bookmark_data in bookmark_datas:
            creator = self._parse_creator_data(bookmark_data)

            if not creator:
                continue

            creators[creator.id] = creator

        return creators

    async def get_creator(self, creator_id: str, service: str) -> Creator | None:
        creator_data = await self._get_json(
            url=self._api_url + f"/{service}/user/{creator_id}/profile"
        )

        if not creator_data:
            return None

        return self._parse_creator_data(creator_data)

    async def get_posts(self, creator: Creator) -> dict[str, Post]:
        post_datas = await self._step_items(
            url=self._api_url + f"/{creator.service}/user/{creator.id}/posts",
            params={
                "sort": "recent"
            },
            key="posts"
        )

        if not post_datas:
            return {}

        posts = {}
        for post_data in post_datas:
            try:
                post_id = post_data["id"]
                title = post_data["title"]
                caption = post_data["captionText"]
                added = post_data["added"]
                published = post_data["published"]
                bookmarked = post_data["bookmarked"]
                attachments = post_data["attachments"]

            except KeyError as e:
                self._logger.error(e)
                continue

            if not attachments:
                continue

            if title:
                title = normalise_string(title)

            if caption:
                caption = normalise_string(caption)

            published = datetime.fromtimestamp(published)
            added = datetime.fromtimestamp(added)
            path = creator.path / published.strftime("%Y/%m - %B")
            url = creator.url + f"/post/{post_id}"
            attachments = self._parse_attachment_datas(
                attachments,
                root_path=path,
                published=published,
            )

            post = Post(
                id=post_id,
                title=title,
                caption=caption,
                added=added,
                published=published,
                bookmarked=bookmarked,
                path=path,
                url=url,
                attachments=tuple(attachments)
            )

            posts[post.id] = post

        return posts

    async def get_dms(self, creator: Creator) -> dict:
        dm_datas = await self._step_items(
            url=self._api_url + f"/{creator.service}/user/{creator.id}/dms",
            params={
                "sort": "recent"
            },
            key="dms",
        )

        if not dm_datas:
            return {}

        dms = {}
        for dm_data in dm_datas:
            try:
                dm_id = dm_data["id"]
                caption = dm_data["contentText"]
                bookmarked = dm_data["bookmarked"]
                attachments = dm_data["attachments"]

            except KeyError as e:
                self._logger.error(e)
                continue

            if caption:
                caption = normalise_string(caption)

            path = creator.path / "dms"
            url = creator.url + f"/dm/{dm_id}"
            attachments = self._parse_attachment_datas(
                attachments,
                root_path=path
            )

            dm = DM(
                id=dm_id,
                caption=caption,
                bookmarked=bookmarked,
                path=path,
                url=url,
                attachments=tuple(attachments),
            )
            dms[dm.id] = dm

        return dms

    async def download(self, creator: Creator, attachment: Attachment) -> tuple[int, float | int]:
        if attachment.path.exists():
            return 0, 0

        temp_file_path = None
        downloaded_bytes = 0

        try:
            async with self._semaphore:
                start_time = time.time()
                creator.temp_path.mkdir(parents=True, exist_ok=True)

                with NamedTemporaryFile(
                    delete=False,
                    suffix=attachment.path.suffix,
                    dir=creator.temp_path,
                    mode="wb",
                ) as temp_file:
                    temp_file_path = Path(temp_file.name)

                    async with self._client.stream("GET", attachment.url) as response:
                        response.raise_for_status()

                        async for chunk in response.aiter_bytes(1024):
                            if chunk:
                                temp_file.write(chunk)
                                downloaded_bytes += len(chunk)

            if (
                temp_file_path
                and temp_file_path.is_file()
                and not attachment.path.exists()
            ):
                time_taken = time.time() - start_time
                attachment.path.parent.mkdir(parents=True, exist_ok=True)
                temp_file_path.replace(attachment.path)

                return downloaded_bytes, time_taken

        except httpx.HTTPError as e:
            self._logger.error(e)

        finally:
            if temp_file_path:
                temp_file_path.unlink(missing_ok=True)

        return 0, 0

    async def _get(self, url: str, **kwargs) -> httpx.Response | None:
        try:
            response = await self._client.get(url, **kwargs)
            response.raise_for_status()
            self._logger.debug(f"GET {response.status_code}: {url}")
            return response

        except httpx.HTTPError as e:
            self._logger.error(e)
            return None

    async def _get_json(self, url: str, **kwargs) -> dict | None:
        response = await self._get(url, **kwargs)

        if not response:
            return None

        try:
            return response.json()

        except JSONDecodeError as e:
            self._logger.error(e)
            return None

    async def _post(self, url: str, **kwargs) -> httpx.Response | None:
        try:
            response = await self._client.post(url, **kwargs)
            response.raise_for_status()
            self._logger.debug(f"POST {response.status_code}: {url}")
            return response

        except httpx.HTTPError as e:
            self._logger.error(e)

    async def _sleep(self):
        await asyncio.sleep(self._rate_limit_sleep)

    async def _step_items(self, url: str, key: str, **kwargs) -> list[dict]:
        items = []
        step = 0
        step_by = 50
        params = kwargs.get("params", {})

        while True:
            offset = step * step_by
            params["o"] = offset

            response = await self._get_json(url, params=params)

            if not isinstance(response, dict):
                self._logger.error(f"failed to get JSON response from {url}?o={offset}")
                return []

            page_items = response.get(key)

            if page_items is None:
                self._logger.error(f"no items found from {url}?o={offset} with key {key}")
                return []

            if not isinstance(page_items, list):
                self._logger.error(f"expected a list of items from {url}?o={offset} with key {key}")
                return []

            if not page_items:
                break

            items.extend(page_items)

            if len(page_items) < step_by:
                break

            step += 1
            await self._sleep()

        return items

    def _parse_creator_data(self, creator_data: dict) -> Creator | None:
        try:
            creator_id = creator_data["id"]
            name = creator_data["name"]
            display_name = creator_data["displayName"]
            service = creator_data["service"]
            indexed = creator_data["indexed"]
            updated = creator_data["updated"]
            content_updated = creator_data["contentUpdated"]
            bookmarked = creator_data["bookmarked"]
            post_count = creator_data["postCount"]
            video_count = creator_data["videoCount"]
            gender = creator_data["gender"]

        except KeyError as e:
            self._logger.error(e)
            return None

        indexed = datetime.fromtimestamp(indexed)
        updated = datetime.fromtimestamp(updated)
        content_updated = datetime.fromtimestamp(content_updated)
        path = self._config.download_dir / f"{name} ({service})"
        temp_path = path / ".temp"
        url = self._base_url + f"/creators/{service}/{creator_id}"

        return Creator(
            id=creator_id,
            name=name,
            display_name=display_name,
            service=service,
            indexed=indexed,
            updated=updated,
            content_updated=content_updated,
            bookmarked=bookmarked,
            post_count=post_count,
            video_count=video_count,
            gender=gender,
            path=path,
            temp_path=temp_path,
            url=url,
        )

    def _parse_attachment_datas(
            self,
            attachment_datas: list[dict],
            root_path: Path,
            published: datetime | None = None,
    ) -> list[Attachment]:
        attachments = []

        for attachment_data in attachment_datas:
            try:
                storage_key = attachment_data["storageKey"]
                size = attachment_data["bytes"]
                original_filename = attachment_data["originalFilename"]
                original_id = attachment_data["id"]

            except KeyError as e:
                self._logger.error(e)
                continue

            original_filename = Path(original_filename)
            attachment_id = get_file_id(original_id)
            path = get_file_path(attachment_id, original_filename.suffix, root_path, published)
            url = "https://cdn.cum.st/media/" + f"{storage_key}/original{original_filename.suffix}"

            attachment = Attachment(
                id=attachment_id,
                path=path,
                size=size,
                url=url,
            )
            attachments.append(attachment)

        return attachments