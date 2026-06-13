import subprocess
import sys
import os


def _ytdlp_cmd() -> list[str]:
    """Return the command to invoke yt-dlp, preferring the module form for reliability."""
    import shutil
    if shutil.which("yt-dlp"):
        return ["yt-dlp"]
    # fallback: run as python module
    return [sys.executable, "-m", "yt_dlp"]


def download_track(url: str, output_dir: str = ".") -> str:
    """Download audio from SoundCloud URL using yt-dlp. Returns path to downloaded file."""
    output_template = os.path.join(output_dir, "%(title)s.%(ext)s")
    cmd = _ytdlp_cmd() + [
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", "0",
        "-o", output_template,
        "--print", "after_move:filepath",
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp error:\n{result.stderr}")

    # last non-empty line is the filepath
    lines = [l.strip() for l in result.stdout.strip().splitlines() if l.strip()]
    if not lines:
        raise RuntimeError("yt-dlp did not return a file path")
    return lines[-1]


def get_track_info(url: str) -> dict:
    """Return title and artist metadata from SoundCloud URL."""
    import json
    cmd = _ytdlp_cmd() + [
        "--dump-json",
        "--no-playlist",
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp error:\n{result.stderr}")
    data = json.loads(result.stdout)
    return {
        "title": data.get("title", ""),
        "artist": data.get("uploader", data.get("artist", "")),
        "duration": data.get("duration", 0),
    }
