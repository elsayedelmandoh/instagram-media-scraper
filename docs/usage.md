# How the CLI works

## `reel`: one video

The CLI accepts a canonical HTTPS Instagram reel URL, drops its tracking parameters, and makes one authenticated request to Instagram without following redirects. It gives the returned HTML to the original `instascrape` parser to find a video URL. If Instagram sends the visitor to login or sends a recognized login page, the CLI tells you to refresh the session. If the page no longer exposes parseable data, the CLI reports that rather than reporting a download.

The session value is only used for the request to the Instagram reel page. It is not passed to the parser, printed in the CLI, written to a file, or sent to the media CDN.

## `scan`: a bounded browser search

The browser keeps its own local Chrome profile. With `--login`, you enter your credentials directly in Chrome. Without it, the CLI checks for a session using [WebDriver's cookie command](https://www.selenium.dev/documentation/webdriver/interactions/cookies/). If you move the profile, pass the same `--profile-dir` on future runs. Do not share or check in the directory: it stores Chrome session data. If you no longer want to reuse it, close Chrome and remove that dedicated profile.

The tool opens an `@handle` directly, or uses a [Selenium explicit wait](https://www.selenium.dev/documentation/webdriver/waits/) to select an exact visible profile or hashtag result through Instagram Search. It collects unique post and reel links from that page, up to the requested limit. It then reads the JSON response used by the original notebook if Instagram still provides it. For carousels it saves one video or image per child; it does not also save a video's thumbnail. A login, block, or unsupported post response ends the scan. Files already downloaded are retained.

## Downloads

The downloader requests HTTPS media only from Instagram or Meta CDN domains, without passing the Instagram session and without following redirects. It checks the response type, streams the file to disk, keeps filenames that already exist, and removes incomplete files when it detects a failed transfer. Supported types are JPEG, PNG, WebP, GIF, and MP4. There is no bulk retry or login automation.
