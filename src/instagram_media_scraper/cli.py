"""CLI entry point."""

import argparse
from contextlib import closing
import sys

import requests

from .browser import scan_posts
from .core import LoginRequired, ScraperError, output_path, save_media
from .reel import reel_link, reel_media, session_id


def bounded(low, high):
    def parse(value):
        try:
            result = int(value)
        except ValueError:
            result = low - 1
        if not low <= result <= high:
            raise argparse.ArgumentTypeError(f"enter an integer from {low} to {high}")
        return result
    return parse


def arguments(argv):
    parser = argparse.ArgumentParser(description="Download media from Instagram using your own session.")
    commands = parser.add_subparsers(dest="command", required=True)
    reel = commands.add_parser("reel", help="Download one reel from its URL.")
    reel.add_argument("url", help="An HTTPS instagram.com/reel/... link.")
    reel.add_argument("--prompt-session", action="store_true", help="Prompt for the session ID without echoing it.")
    scan = commands.add_parser("scan", help="Find posts by @handle or exact search result in Chrome.")
    scan.add_argument("target", help="An @handle or a search term (quote it if it contains spaces).")
    scan.add_argument("--profile-dir", type=output_path, default=".chrome-profile",
                      help="Dedicated local Chrome profile (default: .chrome-profile).")
    scan.add_argument("--login", action="store_true", help="Sign in manually in Chrome before scanning.")
    scan.add_argument("--limit", type=bounded(1, 25), default=5, help="Max posts to read (default: 5).")
    scan.add_argument("--scrolls", type=bounded(0, 10), default=2, help="Max page scrolls (default: 2).")
    scan.add_argument("--pause", type=bounded(2, 30), default=5, help="Seconds between scrolls and post reads (default: 5).")
    for command in (reel, scan):
        command.add_argument("--output", type=output_path, default="downloads", help="Output directory (default: downloads).")
    return parser.parse_args(argv)


def download(posts, output):
    downloaded = kept = missing = 0
    with requests.Session() as session:
        for code, assets in posts:
            if not assets:
                missing += 1
                print(f"No downloadable media in {code}.", file=sys.stderr)
            for number, asset in enumerate(assets, 1):
                path, is_new = save_media(session, asset, code, number, output)
                if is_new:
                    downloaded += 1
                    print(f"Saved {path}")
                else:
                    kept += 1
                    print(f"Kept existing {path}")
    if not downloaded and not kept:
        raise ScraperError("No downloadable media found.")
    print(f"Downloaded {downloaded}; kept {kept} existing; skipped {missing} posts with no media.")


def main(argv=None):
    args = arguments(argv)
    try:
        if args.command == "reel":
            url, _ = reel_link(args.url)
            code, asset = reel_media(url, session_id(prompt=args.prompt_session))
            download([(code, [asset])], args.output)
        else:
            if not args.target.strip():
                raise ScraperError("Enter an @handle or a search term.")
            with closing(scan_posts(args.target.strip(), args.profile_dir, args.login, args.limit,
                                    args.scrolls, args.pause, lambda text: print(text, flush=True))) as posts:
                download(posts, args.output)
    except LoginRequired as error:
        print(f"Error: {error}", file=sys.stderr)
        return 3
    except ScraperError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except OSError:
        print("Error: Could not read or write the requested local files.", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 130
    return 0
