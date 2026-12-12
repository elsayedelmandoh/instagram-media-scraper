import json
import socket
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from instagram_media_scraper import browser, cli, core, reel

POST = "https://www.instagram.com/reel/Test_Reel/"
VIDEO = "https://test.cdninstagram.com/test.mp4"
IMAGE = "https://test.fbcdn.net/test.jpg"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("A test tried to open a network connection")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.delenv("INSTAGRAM_SESSION_ID", raising=False)


def response(status=200, *, content=b"", mime="video/mp4", redirect=None):
    result = requests.Response()
    result.status_code = status
    result.encoding = "utf-8"
    result._content = content
    result._content_consumed = True
    result.headers["Content-Type"] = mime
    if redirect:
        result.headers["Location"] = redirect
    return result


def test_cli_no_session(capsys, monkeypatch):
    request = Mock(side_effect=AssertionError("Unexpected HTTP request"))
    monkeypatch.setattr(reel.requests, "get", request)
    assert cli.main(["reel", POST]) == 3
    result = capsys.readouterr()
    assert not result.out
    assert "Not logged in" in result.err and "--prompt-session" in result.err
    request.assert_not_called()


def test_scan_missing_profile(tmp_path, capsys, monkeypatch):
    chrome = Mock(side_effect=AssertionError("Unexpected Chrome startup"))
    monkeypatch.setattr(browser, "chrome", chrome)
    assert cli.main(["scan", "@example", "--profile-dir", str(tmp_path / "absent")]) == 3
    assert "Not logged in" in capsys.readouterr().err
    chrome.assert_not_called()


@pytest.mark.parametrize("value", ["bad\r\nsession", "a;b", "a b", "example=example; other=x"])
def test_malformed_session_rejected(value, monkeypatch):
    monkeypatch.setenv("INSTAGRAM_SESSION_ID", value)
    with pytest.raises(core.LoginRequired) as err:
        reel.session_id()
    assert value not in str(err.value)


@pytest.mark.parametrize("url", ["http://instagram.com/reel/x", "https://instagram.com.fake/reel/x",
                                "https://instagram.com@fake.test/reel/x", "https://instagram.com/reel/..",
                                "https://instagram.com:443/reel/x", "https://instagr.am/reel/x"])
def test_post_link_rejects_bad_urls(url):
    with pytest.raises(core.ScraperError):
        core.post_link(url)


def test_spell_out_the_reel_route(capsys):
    assert cli.main(["reel", "https://www.instagram.com/p/Valid/"]) == 1
    assert "requires an Instagram /reel/ URL" in capsys.readouterr().err


@pytest.mark.parametrize("status, redirect, body", [
    (401, None, b""), (302, "/accounts/login/?next=reel", b""),
    (200, None, b'<form action="/accounts/login/"><input name="password"></form>'),
    (200, None, b'<script>window._sharedData = {"config":{},"entry_data":{"LoginAndSignupPage":[]}};</script>'),
])
def test_reel_reports_expired_login(monkeypatch, capsys, status, redirect, body):
    monkeypatch.setenv("INSTAGRAM_SESSION_ID", "offline-fixture-only")
    get = Mock(return_value=response(status, content=body, redirect=redirect))
    monkeypatch.setattr(reel.requests, "get", get)
    assert cli.main(["reel", POST]) == 3
    assert "offline-fixture-only" not in capsys.readouterr().err
    assert get.call_count == 1
    assert get.call_args.kwargs["allow_redirects"] is False


def test_reel_reports_layout_change(monkeypatch):
    monkeypatch.setattr(reel.requests, "get", Mock(return_value=response(content=b"<body>changed</body>")))
    with pytest.raises(core.ScraperError, match="format this parser supports"):
        reel.reel_media(POST, "offline-fixture-only")


def test_reel_end_to_end_offline(monkeypatch, capsys, tmp_path):
    payload = {"config": {}, "entry_data": {"PostPage": [{"graphql": {"shortcode_media": {"video_url": VIDEO}}}]}}
    html = f"<script>window._sharedData = {json.dumps(payload)};</script>"
    post_request = Mock(return_value=response(content=html.encode()))
    media_request = Mock(return_value=response(content=b"offline test data"))
    monkeypatch.setattr(reel.requests, "get", post_request)
    monkeypatch.setattr(requests.Session, "get", media_request)
    monkeypatch.setenv("INSTAGRAM_SESSION_ID", "offline-fixture-only")
    assert cli.main(["reel", POST + "?utm_medium=test", "--output", str(tmp_path)]) == 0
    assert (tmp_path / "videos/Test_Reel-01.mp4").read_bytes() == b"offline test data"
    assert post_request.call_args.args == (POST,)
    assert post_request.call_args.kwargs["cookies"] == {"sessionid": "offline-fixture-only"}
    assert media_request.call_args.args == (VIDEO,)
    assert "cookies" not in media_request.call_args.kwargs
    assert "offline-fixture-only" not in capsys.readouterr().out


def test_post_json_carousel_selection():
    photo = {"image_versions2": {"candidates": [{"url": IMAGE}]}}
    video = {**photo, "video_versions": [{"url": VIDEO}]}
    payload = {"items": [{"carousel_media": [photo, video, video, {}]}, {"image_versions2": []}]}
    assert core.post_media(payload) == [core.Media(IMAGE, "images"), core.Media(VIDEO, "videos")]


def test_scan_end_to_end_offline(monkeypatch, tmp_path, capsys):
    pytest.importorskip("selenium")
    link = SimpleNamespace(get_attribute=lambda name: "/p/Abc_1/")
    payload = {"items": [{"image_versions2": {"candidates": [{"url": IMAGE}]}}]}
    json_element = SimpleNamespace(text=json.dumps(payload))
    paths = []

    class OfflineDriver:
        def get(self, url):
            paths.append(url)
            self.current_url = url

        def get_cookie(self, name):
            assert name == "sessionid"
            return {"value": "offline-fixture-only"}

        def find_elements(self, by, selector):
            return {"pre": [json_element], browser.POST_ANCHORS: [link]}.get(selector, [])

    @contextmanager
    def offline_chrome(profile):
        assert profile == tmp_path
        yield OfflineDriver()

    monkeypatch.setattr(browser, "chrome", offline_chrome)
    monkeypatch.setattr(requests.Session, "get", Mock(return_value=response(content=b"test photo", mime="image/jpeg")))
    assert cli.main(["scan", "@example", "--profile-dir", str(tmp_path), "--limit", "1",
                     "--output", str(tmp_path / "out")]) == 0
    assert paths == [core.BASE + "/", core.BASE + "/example/", core.BASE + "/p/Abc_1/?__a=1&__d=dis"]
    assert (tmp_path / "out/images/Abc_1-01.jpg").read_bytes() == b"test photo"
    assert "Downloaded 1" in capsys.readouterr().out


def test_scan_no_cookie():
    driver = SimpleNamespace(current_url=core.BASE, get_cookie=lambda name: None)
    with pytest.raises(core.LoginRequired, match="Not logged in"):
        browser.check_login(driver)


@pytest.mark.parametrize("payload, error_type", [
    ({"message": "login_required"}, core.LoginRequired),
    ({"message": "Please wait a few minutes"}, core.ScraperError),
    ({"unexpected": True}, core.ScraperError),
    ([], core.ScraperError),
])
def test_scan_stops_on_error_payload(payload, error_type):
    driver = SimpleNamespace(current_url=POST, get=Mock(), get_cookie=lambda name: {"name": name},
                             find_elements=Mock(side_effect=lambda by, selector: [SimpleNamespace(text=json.dumps(payload))]
                                                if selector == "pre" else []))
    with pytest.raises(error_type):
        browser.read_post(driver, POST)


@pytest.mark.parametrize("url", ["https://fbcdn.net.bad.test/a", "http://cdninstagram.com/a",
                                 "https://cdninstagram.com@other.test/a", "file:///etc/passwd"])
def test_untrusted_media_host_is_never_requested(tmp_path, url):
    session = Mock()
    with pytest.raises(core.ScraperError, match="unsupported media host"):
        core.save_media(session, core.Media(url, "videos"), "Code", 1, tmp_path)
    session.get.assert_not_called()


def test_save_media_never_overwrites(tmp_path):
    session = Mock()
    session.get.side_effect = [response(content=b"first"), response(content=b"second")]
    asset = core.Media(VIDEO, "videos")
    path, saved = core.save_media(session, asset, "Code", 1, tmp_path)
    assert saved
    assert core.save_media(session, asset, "Code", 1, tmp_path) == (path, False)
    assert path.read_bytes() == b"first"


def test_save_media_removes_incomplete_file(tmp_path):
    data = response()

    def interrupted(_):
        yield b"partial"
        raise requests.ConnectionError("simulated interruption")

    data.iter_content = interrupted
    session = Mock()
    session.get.return_value = data
    with pytest.raises(core.ScraperError, match="Media download failed"):
        core.save_media(session, core.Media(VIDEO, "videos"), "Code", 1, tmp_path)
    assert not list(tmp_path.rglob("*.mp4"))


def test_save_media_does_not_follow_redirect(tmp_path):
    session = Mock()
    session.get.return_value = response(302, redirect="https://unexpected.test/test.mp4")
    with pytest.raises(core.ScraperError, match="HTTP 302"):
        core.save_media(session, core.Media(VIDEO, "videos"), "Code", 1, tmp_path)
    assert session.get.call_count == 1
    assert session.get.call_args.kwargs["allow_redirects"] is False
    assert not list(tmp_path.iterdir())


def test_scan_login_form_overrides_stale_cookie():
    driver = SimpleNamespace(current_url=core.BASE, get_cookie=lambda name: {"name": name},
                             find_elements=lambda by, selector: [object()])
    with pytest.raises(core.LoginRequired, match="Not logged in"):
        browser.check_login(driver)


def test_keyword_selects_exact_instagram_result():
    pytest.importorskip("selenium")
    search = Mock()
    icon = Mock()
    links = [
        SimpleNamespace(text="Sample", is_displayed=lambda: True,
                        get_attribute=lambda attr: "https://example.invalid/sample/"),
        SimpleNamespace(text="Sample Extra", is_displayed=lambda: True,
                        get_attribute=lambda attr: core.BASE + "/sample_extra/"),
        SimpleNamespace(text="Sample", is_displayed=lambda: True,
                        get_attribute=lambda attr: core.BASE + "/sample/?tracking=1"),
    ]
    driver = Mock(current_url=core.BASE, get_cookie=Mock(return_value={"name": "sessionid"}))
    driver.find_elements.side_effect = lambda by, selector: {
        '[aria-label="Search"]': [icon], 'a[href]': links,
    }.get(selector, [] if selector == browser.LOGIN_FORM else [search])
    browser.open_target(driver, "Sample")
    search.send_keys.assert_called_once_with("Sample")
    driver.get.assert_called_once_with(core.BASE + "/sample/")
