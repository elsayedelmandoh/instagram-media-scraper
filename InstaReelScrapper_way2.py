"""Compatibility entry point. Install the package before running this file."""

import sys

from instagram_media_scraper.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["reel", *sys.argv[1:]]))
