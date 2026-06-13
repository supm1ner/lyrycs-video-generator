import os
import re
import requests
import lyricsgenius
from dotenv import load_dotenv

load_dotenv()

GENIUS_TOKEN = os.getenv("GENIUS_ACCESS_TOKEN")


def _clean(text: str) -> str:
    text = re.sub(r"\[.*?\]", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _parse_lrc(lrc_text: str) -> list[dict]:
    """Parse .lrc format into list of {time, text} dicts."""
    result = []
    for line in lrc_text.splitlines():
        m = re.match(r"\[(\d+):(\d+\.\d+)\](.*)", line)
        if m:
            minutes, seconds, text = int(m.group(1)), float(m.group(2)), m.group(3).strip()
            if text:
                result.append({"time": round(minutes * 60 + seconds, 2), "text": text})
    return result


def _even_distribute(lines: list[str], duration: float) -> list[dict]:
    usable = duration * 0.90
    interval = usable / len(lines)
    return [{"time": round(i * interval, 2), "text": line} for i, line in enumerate(lines)]


def _lrclib_search(artist: str, title: str) -> list[dict] | None:
    """Try lrclib.net for synced lyrics. Returns parsed list or None."""
    try:
        resp = requests.get(
            "https://lrclib.net/api/search",
            params={"artist_name": artist, "track_name": title},
            timeout=10,
        )
        if resp.status_code != 200:
            return None
        for r in resp.json():
            if r.get("syncedLyrics"):
                return _parse_lrc(r["syncedLyrics"])
    except Exception:
        pass
    return None


def _genius_lines(artist: str, title: str) -> list[str]:
    """Fetch plain lyrics from Genius."""
    if not GENIUS_TOKEN:
        raise ValueError("GENIUS_ACCESS_TOKEN not set in .env")
    genius = lyricsgenius.Genius(GENIUS_TOKEN, remove_section_headers=True)
    song = genius.search_song(title, artist) or genius.search_song(title)
    if not song:
        raise LookupError(f"Lyrics not found for '{artist} - {title}'")
    return [l.strip() for l in _clean(song.lyrics).splitlines() if l.strip()]


def _genius_lines_by_id(song_id: int) -> list[str]:
    """Fetch plain lyrics from Genius by song ID."""
    if not GENIUS_TOKEN:
        raise ValueError("GENIUS_ACCESS_TOKEN not set in .env")
    genius = lyricsgenius.Genius(GENIUS_TOKEN, remove_section_headers=True)
    song = genius.search_song(song_id=song_id)
    if not song:
        raise LookupError(f"Could not fetch lyrics for song id {song_id}")
    return [l.strip() for l in _clean(song.lyrics).splitlines() if l.strip()]


def get_timed_lyrics(artist: str, title: str, duration: float) -> list[dict]:
    """lrclib (synced) → Genius (evenly spaced) fallback chain."""
    timed = _lrclib_search(artist, title)
    if timed:
        print("      Using synced lyrics from lrclib.net")
        return timed
    lines = _genius_lines(artist, title)
    print("      No synced lyrics, distributing evenly")
    return _even_distribute(lines, duration)


def timed_lyrics_from_file(lyrics_path: str, duration: float) -> list[dict]:
    """Load lyrics from a plain .txt file (one line per row)."""
    with open(lyrics_path, encoding="utf-8") as f:
        lines = [l.strip() for l in f if l.strip()]
    return _even_distribute(lines, duration) if lines else []


def timed_from_url(genius_url: str, duration: float) -> list[dict]:
    """Get timed lyrics via a Genius page URL. Tries lrclib sync first."""
    # derive a title guess from the URL slug for lrclib
    slug = genius_url.rstrip("/").split("/")[-1].replace("-lyrics", "")
    title_guess = " ".join(slug.split("-"))
    timed = _lrclib_search("", title_guess)
    if timed:
        print("      Using synced lyrics from lrclib.net")
        return timed

    # fall back to Genius API
    headers = {"Authorization": f"Bearer {GENIUS_TOKEN}"}
    resp = requests.get(
        "https://api.genius.com/search",
        headers=headers,
        params={"q": title_guess},
        timeout=15,
    )
    resp.raise_for_status()
    hits = resp.json().get("response", {}).get("hits", [])
    if not hits:
        raise LookupError(f"No results found for: {genius_url}")

    song_id = None
    for hit in hits:
        if hit["result"].get("url", "").rstrip("/") == genius_url.rstrip("/"):
            song_id = hit["result"]["id"]
            break
    if not song_id:
        song_id = hits[0]["result"]["id"]

    lines = _genius_lines_by_id(song_id)
    print("      No synced lyrics, distributing evenly")
    return _even_distribute(lines, duration)
