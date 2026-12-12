"""Single-reel route using the original instascrape parser."""

from collections import deque
from getpass import getpass
import os
import re
import sys
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from instascrape import Reel
from instascrape.exceptions.exceptions import InstagramLoginRedirectError
import requests

from .core import LoginRequired, Media, ScraperError, is_login_url, post_link, safe_media_url, status_error

LOGIN_MESSAGE = (
    "Not logged in to Instagram. Supply a current INSTAGRAM_SESSION_ID or use "
    "--prompt-session to enter it without echo."
)


def session_id(*, prompt=False):
    if prompt:
        if not sys.stdin.isatty():
            raise LoginRequired("--prompt-session requires an interactive terminal.")
        try:
            value = getpass("Instagram session ID (hidden): ")
        except EOFError:
            raise LoginRequired(LOGIN_MESSAGE) from None
    else:
        value = os.environ.get("INSTAGRAM_SESSION_ID", "")
    if not re.fullmatch(r"[A-Za-z0-9._~:%+=/-]{1,1024}", value):
        raise LoginRequired(LOGIN_MESSAGE)
    return value


def reel_link(url):
    url, code = post_link(url)
    if not url.startswith("https://www.instagram.com/reel/"):
        raise ScraperError("The reel command requires an Instagram /reel/ URL.")
    return url, code


def reel_media(url, credential):
    url, code = reel_link(url)
    try:
        # No redirects: the session value must never be sent to a redirect target.
        with requests.get(url, cookies={"sessionid": credential}, timeout=(10, 25),
                          allow_redirects=False) as response:
            location = urljoin(url, response.headers.get("Location", ""))
            if response.status_code == 401 or (300 <= response.status_code < 400 and is_login_url(location)):
                raise LoginRequired(LOGIN_MESSAGE)
            if response.status_code != 200:
                raise status_error(response.status_code)
            soup = BeautifulSoup(response.text, "html.parser")
    except requests.RequestException:
        raise ScraperError("Could not reach Instagram. Check your connection and try again.") from None
    if soup.select_one('input[name="password"], form[action*="/accounts/login"]'):
        raise LoginRequired(LOGIN_MESSAGE)
    reel = Reel(soup)
    try:
        reel.scrape(mapping={"video_url": deque(["video_url"])}, headers={"cookie": "sessionid="})
    except InstagramLoginRedirectError:
        raise LoginRequired(LOGIN_MESSAGE) from None
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        raise ScraperError("Instagram did not expose reel data in a format this parser supports.") from None
    media = getattr(reel, "video_url", None)
    if not safe_media_url(media):
        raise ScraperError("Instagram did not expose a downloadable video for this reel.")
    return code, Media(media, "videos")
