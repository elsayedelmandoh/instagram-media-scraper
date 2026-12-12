# Instagram media scraper

A local command-line tool for downloading Instagram media through two existing scraper
routes. Both need a live Instagram session. Run it only where Meta permits automated
collection and you have permission to download the material. Neither route bypasses
login, private-account restrictions, challenges, or rate limits.

- [What it does](#what-it-does)
- [How it works](#how-it-works)
- [What a run looks like](#what-a-run-looks-like)
- [Install](#install)
- [Run](#run)
- [Tests](#tests)
- [What has been verified](#what-has-been-verified)
- [Repository layout](#repository-layout)
- [History in this repository](#history-in-this-repository)
- [Third-party code and licences](#third-party-code-and-licences)
- [Author](#author)

## What it does

| Command | What it does | What it needs |
| --- | --- | --- |
| `reel` | Downloads the video from one Instagram reel URL using the original [instascrape](https://github.com/chris-greening/instascrape) parser, which is no longer maintained. | Your current Instagram `sessionid`. |
| `scan` | Opens an `@handle` or searches for an exact visible profile or hashtag result in Chrome, then downloads images and videos from a limited number of posts. | Chrome, the Selenium extra, and a signed-in local Chrome profile. |

These routes depend on Instagram's web page and an undocumented post JSON response, not
the official API. Instagram can change either route or refuse access even when you are
signed in. The tool does not export comments, followers, stories, or all results for a
keyword.

## How it works

`reel` takes a canonical HTTPS reel URL, drops its tracking parameters and makes one
authenticated request for the page. It hands the HTML to the `instascrape` parser to find
the video URL. `scan` drives Chrome with Selenium over a dedicated profile, collects post
and reel links from a profile page or an exact search result, then reads the post JSON
Instagram's page loads. Both finish in the same downloader, which writes files under
`downloads/images/` or `downloads/videos/`, names them after the post shortcode, keeps
existing files and deletes incomplete ones.

![The two scraper routes: a reel URL or a keyword in, files on disk out.](docs/figures/fig-instagram-scraper.png)

The diagram above is the original sketch of the two routes, drawn before the CLI; the
commands in [Run](#run) are the current way to use them.

[How the two routes work](docs/usage.md) has the details: what the session value is used
for, what the browser profile stores, and which media types the downloader accepts.

## What a run looks like

![Real terminal output: the CLI help, the sign-in guard on a reel URL, and the test suite passing.](docs/figures/fig-cli-run.png)

The image above is the tool's own output, rendered as a terminal window: `--help`, then a
`reel` call with no session, then the test run. The same output as text:

```
$ uv run instagram-media-scraper --help
usage: instagram-media-scraper [-h] {reel,scan} ...

Download media from Instagram using your own session.

positional arguments:
  {reel,scan}
    reel       Download one reel from its URL.
    scan       Find posts by @handle or exact search result in Chrome.

options:
  -h, --help   show this help message and exit

$ uv run instagram-media-scraper reel 'https://www.instagram.com/reel/Cxyz/'
Error: Not logged in to Instagram. Supply a current INSTAGRAM_SESSION_ID or use
--prompt-session to enter it without echo.
$ echo $?
3

$ uv run --extra browser pytest -q
35 passed in 0.74s
```

A successful download prints one `Saved <path>` line per file and then
`Downloaded N; kept M existing; skipped K posts with no media.` A missing or expired
session prints a sign-in instruction and exits with code 3; other runtime errors exit
with 1.

## Install

Requires Python 3.10 or later. From the repository root, with [uv](https://docs.astral.sh/uv/) installed:

```bash
uv sync --extra browser
uv run instagram-media-scraper --help
```

For `reel` only, `uv sync` is enough. For `scan`, install Chrome; on first use
[Selenium Manager](https://www.selenium.dev/documentation/selenium_manager/) may need
internet access to find and download a matching ChromeDriver.

## Run

Replace `SHORTCODE` and `YOUR_HANDLE` with a reel you may download and your Instagram
handle, respectively.

```bash
uv run instagram-media-scraper reel 'https://www.instagram.com/reel/SHORTCODE/' --prompt-session
uv run instagram-media-scraper scan @YOUR_HANDLE --login --limit 3
```

- `reel`: sign in on `www.instagram.com` in your own browser. In
  [Chrome DevTools](https://developer.chrome.com/docs/devtools/application/cookies), open
  **Application > Storage > Cookies** and find `sessionid` for Instagram. Enter its value
  at the hidden prompt, or provide it as `INSTAGRAM_SESSION_ID` through your local
  environment. Treat it like a password. Don't put it in command arguments, a file in the
  repo, a screenshot, or a message.
- `scan`: use `--login` the first time or if login expires. Sign in directly in the Chrome
  window. Later runs can omit `--login`: the CLI
  [checks the Chrome session cookie](https://www.selenium.dev/documentation/webdriver/interactions/cookies/)
  and reuses `.chrome-profile`; `--profile-dir` can point to a separate directory instead.
  Keep that directory private and out of Git. Use a dedicated profile; do not point it at
  your everyday Chrome data. A keyword such as `"example"` only works when Instagram shows
  an exact visible profile or hashtag result in its English search interface. The tool
  uses [Selenium waits](https://www.selenium.dev/documentation/webdriver/waits/) for
  Search to load; if the layout changes, use `@handle`.
- By default `scan` visits up to five posts and scrolls up to twice. It pauses between
  scrolls and between individual post reads, and it stops on detected login, challenge, or
  rate-limit errors. `--limit`, `--scrolls`, and `--pause` control those bounds. Don't
  retry around a block.
- Both write under `downloads/` by default. `--output` changes the destination. Files go
  in `images/` or `videos/` with the post shortcode and item number in each filename.
  Existing files are kept.

`downloads/`, `.chrome-profile/`, `.env` and `config.py` are in `.gitignore` because they
hold downloaded media and live session data; nothing the tool needs to run is ignored.

## Tests

```bash
uv run --extra browser pytest
```

35 tests, about a second, no network. The tests block network access, feed local responses
to the reel parser, and use a fake WebDriver for the browser route. They verify CLI
behaviour and file handling, not whether Instagram currently serves the expected data to
a live account.

## What has been verified

- The CLI runs: `--help`, argument validation, both sign-in guards and the exit codes
  above were run against this code.
- The offline suite passes: 35 tests.
- The two live routes were not run for this release. No signed-in run has been recorded,
  so there is no screenshot or video of files being downloaded, and the tool has not been
  checked against Instagram's current page since it was written. Treat the first live run
  as a test: if the post JSON has changed, `scan` reports an unsupported post response
  rather than writing a wrong file.

There is no hosted demo. The
[project page on Hugging Face](https://huggingface.co/spaces/elsayedelmandoh/instagram-media-scraper)
is a static overview of the repository, not a running scraper.

## Repository layout

- `src/instagram_media_scraper/`: the CLI, both scraper routes, and the download code.
- `tests/`: offline tests. `InstaReelScrapper_way2.py` is a compatibility wrapper for
  `reel` after installing the package.
- `docs/usage.md`: how the routes and the downloader work.
- `docs/figures/fig-cli-run.png`: the real terminal output shown above.
- `Insta_scraper_V2.ipynb`, `Instagram Scraper - Comments Only.ipynb`, `notebook.ipynb`:
  historical notebooks, retained for reference. Use the CLI for new runs.
- `محتاجين اختراع ... .mp4`: the 74-second Arabic pitch video that came with the project.
  It is not a demo of this tool.

## History in this repository

The notebooks and the pitch video are the 2024 material this CLI was built from; they are
kept as the record of the work and are not maintained. Two screenshots of a third-party
YouTube tutorial that used to sit in this repository were removed: they showed someone
else's video, not this project, and had no licence to redistribute.

## Third-party code and licences

This project is MIT licensed; see [LICENSE](LICENSE).

It depends on [insta-scrape](https://github.com/chris-greening/instascrape) (MIT),
[Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/) (MIT),
[requests](https://requests.readthedocs.io/) (Apache 2.0) and
[Selenium](https://www.selenium.dev/) (Apache 2.0). No third-party media ships in this
repository.

## Author

Elsayed Elmandoh - NLP/LLM Engineer - [elsayedelmandoh.github.io](https://elsayedelmandoh.github.io/)
