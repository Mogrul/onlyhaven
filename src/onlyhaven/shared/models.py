from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class Creator:
    id: str
    name: str
    display_name: str
    service: str
    indexed: datetime
    updated: datetime
    content_updated: datetime
    bookmarked: int
    post_count: int
    video_count: int
    gender: str
    path: Path
    temp_path: Path
    url: str

@dataclass(frozen=True)
class Post:
    id: str
    title: str | None
    caption: str | None
    added: datetime
    published: datetime
    bookmarked: int
    path: Path
    url: str
    attachments: tuple[Attachment, ...]

@dataclass(frozen=True)
class DM:
    id: str
    caption: str | None
    bookmarked: int
    path: Path
    url: str
    attachments: tuple[Attachment, ...]

@dataclass(frozen=True)
class Attachment:
    id: str
    path: Path
    size: int
    url: str