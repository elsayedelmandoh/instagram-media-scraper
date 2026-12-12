"""Validate Instagram links, parse post media, and save downloads."""

from dataclasses import dataclass
from pathlib import Path
import re
from urllib.parse import urlsplit

import requests

BASE = "https://www.instagram.com"
POST_PATH = re.compile(r"/(p|reel)/([A-Za-z0-9_-]{1,64})/?")
MEDIA_HOSTS = ("cdninstagram.com", "fbcdn.net")
FORMATS = {
    "image/jpeg": ("images", ".jpg"),
    "image/png": ("images", ".png"),
    "image/webp": ("images", ".webp"),
    "image/gif": ("images", ".gif"),
    "video/mp4": ("videos", ".mp4"),
}


class ScraperError(Exception):
    """An error whose text is safe to display at the CLI."""


class LoginRequired(ScraperError):
    """No usable Instagram session is available."""


def post_link(value, *, allow_relative=False):
    """Return a canonical Instagram post URL and shortcode."""
    try:
        parts = urlsplit(value)
        local = allow_relative and not parts.scheme and not parts.netloc
        remote = parts.scheme == "https" and parts.netloc.lower() in {
            "instagram.com", "www.instagram.com"
        }
        match = POST_PATH.fullmatch(parts.path)
        if (local or remote) and match:
            kind, code = match.groups()
            return f"{BASE}/{kind}/{code}/", code
    except (ValueError, TypeError):
        pass
    raise ScraperError("Use an HTTPS Instagram post or reel link.")


def is_login_url(url):
    path = urlsplit(url).path.lower().rstrip("/")
    return any(path == p or path.startswith(p + "/") for p in (
        "/accounts/login", "/accounts/suspended", "/accounts/onetap", "/challenge", "/checkpoint"
    ))


def safe_media_url(url):
    if not isinstance(url, str) or any(c.isspace() or ord(c) < 32 for c in url):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        return (parts.scheme == "https" and parts.netloc.lower() == host
                and any(host == suffix or host.endswith("." + suffix) for suffix in MEDIA_HOSTS))
    except ValueError:
        return False


@dataclass(frozen=True)
class Media:
    url: str
    folder: str


def objects(value):
    return (x for x in value if isinstance(x, dict)) if isinstance(value, list) else ()


def first_media(versions, folder):
    return next((Media(x["url"], folder) for x in objects(versions)
                 if safe_media_url(x.get("url"))), None)


def post_media(payload):
    """Extract one playable video or one image for each item/carousel child."""
    assets = []
    seen = set()
    for item in objects(payload.get("items")):
        for child in list(objects(item.get("carousel_media"))) or [item]:
            video = first_media(child.get("video_versions"), "videos")
            images = child.get("image_versions2")
            image = first_media(images.get("candidates"), "images") if isinstance(images, dict) else None
            asset = video or image
            if asset and asset.url not in seen:
                seen.add(asset.url)
                assets.append(asset)
    return assets


def status_error(status):
    if status == 429:
        return ScraperError("Instagram rate-limited the request. Stop and try later.")
    if status == 403:
        return ScraperError("Instagram refused access. Check access to the post in your browser.")
    if status == 404:
        return ScraperError("Instagram could not find this post or media file.")
    return ScraperError(f"Instagram returned HTTP {status}.")


def save_media(session, asset, code, number, output):
    """Download credentials-free from the CDN. Keep existing and complete files only."""
    if not safe_media_url(asset.url):
        raise ScraperError("Instagram returned an unsupported media host.")
    try:
        response = session.get(asset.url, stream=True, timeout=(10, 30), allow_redirects=False)
        with response:
            if response.status_code != 200:
                raise status_error(response.status_code)
            mime = response.headers.get("Content-Type", "").partition(";")[0].strip().lower()
            if mime not in FORMATS or FORMATS[mime][0] != asset.folder:
                raise ScraperError("Instagram returned an unsupported media type.")
            folder, extension = FORMATS[mime]
            path = output / folder / f"{code}-{number:02d}{extension}"
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                file = path.open("xb")
            except FileExistsError:
                return path, False
            try:
                with file:
                    for chunk in response.iter_content(65536):
                        file.write(chunk)
                    if not file.tell():
                        raise ScraperError("Instagram returned an empty media file.")
            except BaseException:
                path.unlink(missing_ok=True)
                raise
            return path, True
    except requests.RequestException:
        raise ScraperError("Media download failed. Check your connection and try again.") from None


def output_path(value):
    return Path(value).expanduser()
