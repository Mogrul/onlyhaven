# OnlyHaven Downloader
A Python-based tool that downloads content from onlyhaven. Simply provide a list of creator urls or enable extracting bookmarks and the downloader will download all content from the creator.

## Requirements

Before getting started, make sure you have the following:

- **[uv](https://docs.astral.sh/uv)** - A fast python package and project manager.

## Download

There are two ways to download the project.

### Option 1: Clone the git

If you have [Git](https://git-scm.com/) installed, open a terminal and run:

```bash
git clone https://github.com/Mogrul/onlyhaven
```

### Option 2: Download from GitHub

1. Visit the [OnlyHaven Downloader GitHub Repository](https://github.com/Mogrul/onlyhaven).
2. Click the green **Code** button.
3. Select **Download ZIP**.
4. Extract the downloaded archive to your preferred directory.

### Setup & Usage

### 1. Install dependencies

Open a terminal in the project directory and run:

```bash
uv sync
```

This will install the required dependencies and create the project's virtual environment.

### 2. Run the downloader

Execute the following command, replacing the example URL with your desire thread URL:

```bash
uv ryn python -m onlyhaven https://example
```

The downloader will then process the url and download all the creators content.

## Command-Line Arguments

The downloader supports several optional command-line arguments to customise its behaviour.

| Argument | Default | Description |
|---|---|---|
| `--debug`| `False`| Enabled debug logging for troubleshooting. |
| `--bookmarks` | `False` | Enables extracting a logged in users bookmarks to download, requires a valid onlyhaven account with `--username` and `--password` provided |
| `--metadata` | `False` | Saves posts, dms, creator metadata to a database file, includes captions, bookmark counters and download stats. |
| `--download-dir` | `Downloads/onlyhaven` | Specifies the directory where downloaded content will be saved. |
| `--database-file` | `onlyhaven.db` | Specifies the file where the metadata database will save information to, defaults to the root of the tool. Only functions with `--metadata` flag. |
| `--username` | `None` | With `--bookmarks` passed, will use this username to login to onlyhaven to extract bookmarks. |
| `--password` | `None` | With `--bookmarks` passed, will use this password to login to onlyhaven to extract bookmarks.|


## Project Information

- **Repository:** [github.com/Mogrul/onlyhaven](https://github.com/Mogrul/onlyhaven)
- **Package manager:** [uv](https://docs.astral.sh/uv/)
- **Language:** Python

## License

This project is licensed under the
[PolyForm Noncommercial License 1.0.0](LICENSE).

You are free to use, modify, and redistribute this software
for non-commercial purposes.

Commercial use is strictly prohibited.