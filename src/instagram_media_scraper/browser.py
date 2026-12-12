"""Selenium route: find posts through Instagram's UI and read their post JSON."""

from contextlib import contextmanager
import json
import re
from time import sleep
from urllib.parse import urlsplit

from .core import BASE, LoginRequired, ScraperError, is_login_url, post_link, post_media

LOGIN_MESSAGE = (
    "Not logged in to Instagram in this Chrome profile. Run scan with --login "
    "and sign in in the Chrome window."
)
LOGIN_FORM = 'input[name="password"], form[action*="/accounts/login"]'
POST_ANCHORS = 'a[href*="/p/"], a[href*="/reel/"]'
ATTEMPT_WAIT = 8


@contextmanager
def chrome(profile):
    try:
        from selenium import webdriver
        from selenium.common.exceptions import WebDriverException
    except ImportError:
        raise ScraperError("Install the Selenium extra first: uv sync --extra browser.") from None
    options = webdriver.ChromeOptions()
    options.add_argument(f"--user-data-dir={profile.resolve()}")
    try:
        driver = webdriver.Chrome(options=options)
    except WebDriverException:
        raise ScraperError(
            "Could not start Chrome. Install Chrome and close any other window using this profile."
        ) from None
    try:
        driver.set_page_load_timeout(30)
        yield driver
    except WebDriverException:
        raise ScraperError("Chrome could not finish loading Instagram.") from None
    finally:
        try:
            driver.quit()
        except WebDriverException:
            pass


def has_session(driver):
    return (not is_login_url(driver.current_url) and bool(driver.get_cookie("sessionid"))
            and not driver.find_elements("css selector", LOGIN_FORM))


def check_login(driver):
    if not has_session(driver):
        raise LoginRequired(LOGIN_MESSAGE)


def signed_in(driver, login, announce):
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.common.exceptions import TimeoutException

    driver.get(f"{BASE}/")
    if login:
        announce("Sign in in the Chrome window and complete any Instagram prompts (up to 3 minutes).")
        try:
            WebDriverWait(driver, 180).until(has_session)
        except TimeoutException:
            raise LoginRequired(LOGIN_MESSAGE) from None
    check_login(driver)


def result_for(driver, keyword):
    for element in driver.find_elements("css selector", 'a[href]'):
        href = element.get_attribute("href") or ""
        parts = urlsplit(href)
        if parts.scheme != "https" or parts.netloc.lower() not in {"www.instagram.com", "instagram.com"}:
            continue
        if not re.fullmatch(r"/[A-Za-z0-9_.]{1,30}/?|/explore/tags/[\w.]+/?", parts.path):
            continue
        words = element.text.splitlines()
        tail = parts.path.strip("/").rsplit("/", 1)[-1]
        if element.is_displayed() and any(
            label.strip().lstrip("@#").casefold() == keyword.lstrip("#").casefold()
            for label in [*words, tail]
        ):
            return BASE + parts.path
    return False


def open_target(driver, target):
    from selenium.common.exceptions import TimeoutException
    from selenium.webdriver.support.ui import WebDriverWait

    if target.startswith("@"):
        if not re.fullmatch(r"@[A-Za-z0-9_.]{1,30}", target) or target in {"@.", "@.."}:
            raise ScraperError("Enter a valid Instagram @handle.")
        driver.get(f"{BASE}/{target[1:]}/")
    else:
        wait = WebDriverWait(driver, ATTEMPT_WAIT)
        try:
            wait.until(lambda d: next((e for e in d.find_elements(
                "css selector", '[aria-label="Search"]') if e.is_displayed()), False)).click()
            search = wait.until(lambda d: next((e for e in d.find_elements(
                "css selector", 'input[placeholder="Search"], input[aria-label="Search input"]'
            ) if e.is_displayed()), False))
            search.clear()
            search.send_keys(target)
            driver.get(wait.until(lambda d: result_for(d, target)))
        except TimeoutException:
            check_login(driver)
            raise ScraperError(
                "No exact search result, or Instagram's Search layout changed. Try an @handle."
            ) from None
    check_login(driver)


def collect_posts(driver, limit, scrolls, pause):
    from selenium.common.exceptions import TimeoutException
    from selenium.webdriver.support.ui import WebDriverWait

    try:
        WebDriverWait(driver, ATTEMPT_WAIT).until(lambda d: d.find_elements("css selector", POST_ANCHORS))
    except TimeoutException:
        check_login(driver)
        return []
    posts = {}
    for attempt in range(scrolls + 1):
        check_login(driver)
        for link in driver.find_elements("css selector", POST_ANCHORS):
            try:
                url, code = post_link(link.get_attribute("href"), allow_relative=True)
            except ScraperError:
                continue
            posts.setdefault(code, url)
            if len(posts) >= limit:
                return list(posts.items())
        if attempt < scrolls:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            sleep(pause)
    return list(posts.items())


def read_post(driver, url):
    driver.get(url + "?__a=1&__d=dis")
    check_login(driver)
    elements = driver.find_elements("tag name", "pre")
    text = elements[0].text if elements else ""
    if not text:
        raise ScraperError("Instagram did not return post JSON. It may have blocked the request or changed this route.")
    try:
        payload = json.loads(text)
    except ValueError:
        raise ScraperError("Instagram returned invalid post JSON.") from None
    if not isinstance(payload, dict):
        raise ScraperError("Instagram returned unexpected post JSON.")
    message = str(payload.get("message", "")).casefold().replace(" ", "_")
    if any(marker in message for marker in ("login_required", "challenge_required", "checkpoint_required")):
        raise LoginRequired(LOGIN_MESSAGE)
    if any(marker in message for marker in ("rate_limit", "try_again_later", "please_wait")):
        raise ScraperError("Instagram rate-limited the request. Stop and try later.")
    if not isinstance(payload.get("items"), list):
        raise ScraperError("Instagram did not return a supported post JSON structure.")
    return post_media(payload)


def scan_posts(target, profile, login, limit, scrolls, pause, announce):
    if not login and not profile.is_dir():
        raise LoginRequired(LOGIN_MESSAGE)
    with chrome(profile) as driver:
        signed_in(driver, login, announce)
        open_target(driver, target)
        posts = collect_posts(driver, limit, scrolls, pause)
        if not posts:
            raise ScraperError("No visible post or reel links found for this target.")
        for index, (code, url) in enumerate(posts):
            if index:
                sleep(pause)
            yield code, read_post(driver, url)
