"""GitHub Releases updater. Downloads the official installer asset and launches it."""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from .config import GITHUB_OWNER, GITHUB_REPO, RELEASE_ASSET_NAME
from .version import VERSION

API_URL = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
USER_AGENT = "ComicBox-Updater"


def _version_tuple(value: str) -> tuple[int, ...]:
    match = re.match(r"^\s*v?(\d+(?:\.\d+)*)", value or "")
    if not match:
        return (0,)
    return tuple(int(part) for part in match.group(1).split("."))


def get_latest_release() -> dict | None:
    if "YOUR_GITHUB_USERNAME" in GITHUB_OWNER:
        return None
    request = urllib.request.Request(
        API_URL,
        headers={"User-Agent": USER_AGENT, "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=8) as response:
        return json.loads(response.read().decode("utf-8"))


def find_update() -> dict | None:
    release = get_latest_release()
    if not release or release.get("draft") or release.get("prerelease"):
        return None
    latest = release.get("tag_name", "")
    if _version_tuple(latest) <= _version_tuple(VERSION):
        return None
    asset = next(
        (item for item in release.get("assets", []) if item.get("name") == RELEASE_ASSET_NAME),
        None,
    )
    if not asset:
        raise RuntimeError(f"GitHub Release 中找不到安装文件：{RELEASE_ASSET_NAME}")
    return {"version": latest.lstrip("v"), "url": asset["browser_download_url"]}


def download_and_install(url: str) -> None:
    """Download the release installer, then let Inno Setup replace the running app."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read()
    if not data or len(data) < 100_000:
        raise RuntimeError("更新文件下载不完整，已取消安装。")

    update_dir = Path(tempfile.gettempdir()) / "ComicBoxUpdate"
    update_dir.mkdir(parents=True, exist_ok=True)
    installer = update_dir / RELEASE_ASSET_NAME
    installer.write_bytes(data)

    # Inno Setup installer. /SILENT keeps the update flow inside the app.
    subprocess.Popen(
        [str(installer), "/SILENT", "/CLOSEAPPLICATIONS", "/RESTARTAPPLICATIONS"],
        close_fds=True,
        cwd=str(update_dir),
    )
