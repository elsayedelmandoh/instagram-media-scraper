# Instagram media scraper

A local command-line tool for downloading Instagram media through two existing scraper routes. Both need a live Instagram session. Run it only where Meta permits automated collection and you have permission to download the material. Neither route bypasses login, private-account restrictions, challenges, or rate limits.

| Command | What it does | What it needs |
| --- | --- | --- |
| `reel` | Downloads the video from one Instagram reel URL using the original [instascrape](https://github.com/chris-greening/instascrape) parser, which is no longer maintained. | Your current Instagram `sessionid`. |
| `scan` | Opens an `@handle` or searches for an exact visible profile or hashtag result in Chrome, then downloads images and videos from a limited number of posts. | Chrome, the Selenium extra, and a signed-in local Chrome profile. |

These routes depend on Instagram's web page and an undocumented post JSON response, not the official API. Instagram can change either route or refuse access even when you are signed in. The tool does not export comments, followers, stories, or all results for a keyword.

## Contents

- [Install](#install)
- [Run](#run)
- [Tests](#tests)
- [Results](#results)
- [Repository layout](#repository-layout)
- [Author](#author)

## Install

Requires Python 3.10 or later. From the repository root, with [uv](https://docs.astral.sh/uv/) installed:

```bash
uv sync --extra browser
uv run instagram-media-scraper --help
```

For `reel` only, `uv sync` is enough. For `scan`, install Chrome; on first use [Selenium Manager](https://www.selenium.dev/documentation/selenium_manager/) may need internet access to find and download a matching ChromeDriver.

## Run

Replace `SHORTCODE` and `YOUR_HANDLE` with a reel you may download and your Instagram handle, respectively.

```bash
uv run instagram-media-scraper reel 'https://www.instagram.com/reel/SHORTCODE/' --prompt-session
uv run instagram-media-scraper scan @YOUR_HANDLE --login --limit 3
```

- `reel`: sign in on `www.instagram.com` in your own browser. In [Chrome DevTools](https://developer.chrome.com/docs/devtools/application/cookies), open **Application > Storage > Cookies** and find `sessionid` for Instagram. Enter its value at the hidden prompt, or provide it as `INSTAGRAM_SESSION_ID` through your local environment. Treat it like a password. Don't put it in command arguments, a file in the repo, a screenshot, or a message.
- `scan`: use `--login` the first time or if login expires. Sign in directly in the Chrome window. Later runs can omit `--login`: the CLI [checks the Chrome session cookie](https://www.selenium.dev/documentation/webdriver/interactions/cookies/) and reuses `.chrome-profile`; `--profile-dir` can point to a separate directory instead. Keep that directory private and out of Git. Use a dedicated profile; do not point it at your everyday Chrome data. A keyword such as `"example"` only works when Instagram shows an exact visible profile or hashtag result in its English search interface. The tool uses [Selenium waits](https://www.selenium.dev/documentation/webdriver/waits/) for Search to load; if the layout changes, use `@handle`.
- By default `scan` visits up to five posts and scrolls up to twice. It pauses between scrolls and between individual post reads, and it stops on detected login, challenge, or rate-limit errors. `--limit`, `--scrolls`, and `--pause` control those bounds. Don't retry around a block.
- Both write under `downloads/` by default. `--output` changes the destination. Files go in `images/` or `videos/` with the post shortcode and item number in each filename. Existing files are kept. A detected missing or expired session prints a sign-in instruction and exits with code `3`; other runtime errors exit with `1`.

See [how the two routes work](docs/usage.md) for more detail.

## Tests

```bash
uv run --extra browser pytest
```

The tests block network access, feed local responses to the reel parser, and use a fake WebDriver for the browser route. They verify CLI behavior and file handling, not whether Instagram currently serves the expected data to a live account.

## Results

![What the two scraper routes do, from a reel URL or a keyword to files on disk.](docs/figures/fig-instagram-scraper.png)

This is the original diagram of the two routes, not output from a run. It predates the CLI; use the session setup under [Run](#run), not the diagram's old instructions. There is no live run screenshot or recording: both routes require a live Instagram session, and no signed-in run has been verified for this release.

[1.png](1.png) and [2.png](2.png) are frames from a YouTube tutorial used while planning the project in April 2024. They show the tutorial, not output from this tool. The original Arabic MP4 is the project pitch, not a product demo. The [Hugging Face Space](https://huggingface.co/spaces/elsayedelmandoh/instagram-media-scraper) is a placeholder; it does not run the tool.

## Repository layout

- `src/instagram_media_scraper/`: the CLI, both scraper routes, and the download code.
- `tests/`: offline tests. `InstaReelScrapper_way2.py` is a compatibility wrapper for `reel` after installing the package.
- `Insta_scraper_V2.ipynb`, `Instagram Scraper - Comments Only.ipynb`, and `notebook.ipynb`: historical notebooks, retained for reference. Use the CLI for new runs.

## Author

[Elsayed Elmandoh](https://elsayedelmandoh.github.io/), NLP/LLM Engineer.
