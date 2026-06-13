#!/usr/bin/env python3
"""
Lyric Video Generator
Usage:
    python main.py --url <soundcloud_url> --image <path_to_image> [--output output.mp4]
"""

import argparse
import os
import sys
import tempfile

from soundcloud import download_track, get_track_info
from genius import get_timed_lyrics, timed_lyrics_from_file, timed_from_url
from video import generate_video


def parse_args():
    parser = argparse.ArgumentParser(description="Generate a lyric video from a SoundCloud track.")
    parser.add_argument("--url", required=True, help="SoundCloud track URL")
    parser.add_argument("--image", required=True, help="Path to background image")
    parser.add_argument("--output", default="output.mp4", help="Output video file (default: output.mp4)")
    parser.add_argument("--artist", default=None, help="Override artist name for Genius search")
    parser.add_argument("--title", default=None, help="Override track title for Genius search")
    parser.add_argument("--genius-url", default=None, help="Direct Genius page URL to scrape lyrics from")
    parser.add_argument("--lyrics", default=None, help="Path to .txt file with lyrics (one line per row)")
    return parser.parse_args()


def main():
    args = parse_args()

    if not os.path.exists(args.image):
        print(f"Error: image file not found: {args.image}")
        sys.exit(1)

    with tempfile.TemporaryDirectory() as tmpdir:
        print(f"[1/4] Fetching track info from SoundCloud...")
        info = get_track_info(args.url)
        print(f"      {info['artist']} - {info['title']} ({info['duration']}s)")

        print(f"[2/4] Downloading audio...")
        audio_path = download_track(args.url, output_dir=tmpdir)
        print(f"      Saved to: {audio_path}")

        print(f"[3/4] Fetching lyrics...")
        if args.lyrics:
            timed = timed_lyrics_from_file(args.lyrics, info["duration"])
            print(f"      Loaded {len(timed)} lines from {args.lyrics}")
        elif args.genius_url:
            print(f"      Scraping Genius URL: {args.genius_url}")
            timed = timed_from_url(args.genius_url, info["duration"])
            print(f"      Got {len(timed)} lines")
        else:
            artist = args.artist or info["artist"]
            title = args.title or info["title"]
            print(f"      Searching Genius for: {artist} - {title}")
            try:
                timed = get_timed_lyrics(artist, title, info["duration"])
                print(f"      Got {len(timed)} lines")
            except LookupError:
                print(f"      Not found on Genius. Use --genius-url or --lyrics to add text manually.")
                timed = []

        print(f"[4/4] Rendering video...")
        generate_video(
            audio_path=audio_path,
            image_path=args.image,
            timed_lyrics=timed,
            output_path=args.output,
        )


if __name__ == "__main__":
    main()
