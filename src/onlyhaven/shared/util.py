import hashlib
from datetime import datetime
from pathlib import Path


def get_file_id(original_id: str) -> str:
    return hashlib.blake2b(
        original_id.encode(),
        digest_size=8
    ).hexdigest()

def get_file_path(
        file_id: str,
        suffix: str,
        root_path: Path,
        published: datetime | None,
):
    if published:
        return root_path / (
            published.strftime("(%Y-%m-%d) ") +
            file_id +
            suffix
        )

    else:
        return root_path / (file_id + suffix)


def normalise_string(string: str) -> str:
    return string.encode("utf-8", errors="replace").decode("utf-8")


def format_bytes(size: int | float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024:
            return f"{size:.2f} {unit}"

        size /= 1024

    return f"{size:.2f} PB"


def format_duration(seconds: float | int) -> str:
    if seconds < 1:
        return f"{seconds * 1000:.0f}ms"

    if seconds < 60:
        return f"{seconds:.2f}s"

    minutes, seconds = divmod(seconds, 60)

    if minutes < 60:
        return f"{int(minutes)}m {seconds:.0f}s"

    hours, minutes = divmod(minutes, 60)

    return f"{int(hours)}h {int(minutes)}m {seconds:.0f}s"