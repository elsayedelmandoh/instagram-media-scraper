# Instagram media scraper

Live demo: https://huggingface.co/spaces/elsayedelmandoh/instagram-media-scraper — a placeholder page for now; nothing runs there yet.


Scripts that pull media off Instagram, plus the video pitch that came with the idea.

## Figure

![What the two scraper routes do, from a reel URL or a keyword to files on disk.](docs/figures/fig-instagram-scraper.png)

What the two routes do, drawn from the scripts and notebooks: the single-reel download and the Selenium walk from a handle or keyword to downloaded media. There is no screenshot of a run in this repository, because both routes need a live Instagram session and its session id.

## What is here

| Path | What it is |
| --- | --- |
| `InstaReelScrapper_way2.py` | Downloads a single reel with `instascrape`, using a logged-in `sessionid` in the request headers |
| `Instagram Scraper - Comments Only.ipynb` | Selenium flow: open Instagram, log in, search a handle or keyword, scroll the page, collect post URLs, then walk each post's JSON to collect media URLs and dates and download images and videos into separate folders |
| `Insta_scraper_V2.ipynb`, `notebook.ipynb` | Earlier passes at the same scraper |
| `1.png`, `2.png` | Frames from a YouTube tutorial he was following in April 2024 while planning the app. They show the tutorial, not output of these scripts |
| `محتاجين اختراع...mp4` | A short Arabic video making the case for an app like this: something that saves the time spent on all this by hand |

## Notes

Both routes depend on a live Instagram session. The script needs your own `sessionid` pasted in, and that id changes every time you log out. Instagram's rate limiting means repeated requests stop working; the notebooks pause between scrolls for the same reason. Use it on your own account and data.

## Author

Developed by

* Elsayed Elmandoh - NLP/LLM Engineer - [elsayedelmandoh.github.io](https://elsayedelmandoh.github.io/)
