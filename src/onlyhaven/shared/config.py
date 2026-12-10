import sys
from argparse import Namespace, ArgumentParser
from pathlib import Path
from urllib.parse import urlparse


def _get_args() -> Namespace:
    parser = ArgumentParser()

    parser.add_argument(
        "--debug",
        action="store_true",
        help="enable debug mode",
    )

    parser.add_argument(
        "--bookmarks",
        action="store_true",
        help="scrape bookmarks",
    )

    parser.add_argument(
        "--username",
        help="cum.st username, required for --bookmarks",
    )

    parser.add_argument(
        "--password",
        help="cum.st password, required for --bookmarks",
    )

    parser.add_argument(
        "--download-dir",
        type=Path,
        default=Path.home() / "Downloads" / "onlyhaven",
        help="directory to save downloaded files",
    )

    parser.add_argument(
        "--metadata",
        action="store_true",
        help="save metadata to database file",
    )

    parser.add_argument(
        "--database-file",
        type=Path,
        default=Path("onlyhaven.db"),
        help="path to metadata database file",
    )

    parser.add_argument(
        "urls",
        nargs="*",
        default=[],
        help="a list of onlyhaven creators to download"
    )

    return parser.parse_args()

class Config:
    def __init__(self):
        args = _get_args()

        self.debug: bool = args.debug
        self.bookmarks: bool = args.bookmarks
        self.metadata: bool = args.metadata
        self.username: str = args.username
        self.password: str = args.password
        self.download_dir: Path = args.download_dir
        self.database_file: Path = args.database_file
        self.urls: list[str] = args.urls
        self.parsed_urls: list[tuple[str, str]] = []

        self._verify()

    def _verify(self):
        self.download_dir.mkdir(parents=True, exist_ok=True)
        self.database_file.parent.mkdir(parents=True, exist_ok=True)

        if self.bookmarks and not (self.username or self.password):
            print("--bookmarks provided without --username or --password")
            sys.exit(1)

        if not self.bookmarks and not self.urls:
            print("--bookmarks not provided and no urls provided, can't download anything")
            sys.exit(1)

        for url in self.urls:
            parsed = urlparse(url)

            if parsed.netloc != "cum.st":
                continue

            parts = parsed.path.split("/")
            service = parts[2]
            creator_id = parts[3]

            self.parsed_urls.append((creator_id, service))