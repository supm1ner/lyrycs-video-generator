import os
import textwrap
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from moviepy.editor import (
    AudioFileClip,
    ImageClip,
    CompositeVideoClip,
    VideoClip,
)

SIZE = 1080          # output square size in pixels
TEXT_ZONE_H = 260    # height of the bottom text zone in pixels
IMAGE_ZONE_H = SIZE - TEXT_ZONE_H
FONT_SIZE = 52
LINE_SPACING = 16
MAX_CHARS_PER_LINE = 36
BG_COLOR = (0, 0, 0)
TEXT_COLOR = (255, 255, 255)
FPS = 30


def _load_font(size: int):
    font_paths = [
        "C:/Windows/Fonts/segoeuib.ttf",   # Segoe UI Bold — modern, clean
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in font_paths:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _prepare_background(image_path: str) -> np.ndarray:
    """Crop/resize image to fill the top IMAGE_ZONE_H x SIZE area."""
    img = Image.open(image_path).convert("RGB")
    # crop to square first
    w, h = img.size
    side = min(w, h)
    left = (w - side) // 2
    top = (h - side) // 2
    img = img.crop((left, top, left + side, top + side))
    img = img.resize((SIZE, IMAGE_ZONE_H), Image.LANCZOS)
    return np.array(img)


def _make_text_frame(timed_lyrics: list[dict], duration: float):
    """
    Returns a function t -> np.ndarray (H x W x 3) for the text zone.
    Shows only the current lyric line, centered, white text.
    """
    font = _load_font(FONT_SIZE)

    def get_current_index(t: float) -> int:
        idx = 0
        for i, entry in enumerate(timed_lyrics):
            if entry["time"] <= t:
                idx = i
        return idx

    def make_frame(t: float) -> np.ndarray:
        img = Image.new("RGB", (SIZE, TEXT_ZONE_H), BG_COLOR)
        draw = ImageDraw.Draw(img)

        if not timed_lyrics:
            return np.array(img)

        cur = get_current_index(t)
        text = timed_lyrics[cur]["text"]
        wrapped = textwrap.wrap(text, width=MAX_CHARS_PER_LINE) or [text]

        line_heights = []
        for line in wrapped:
            bbox = draw.textbbox((0, 0), line, font=font)
            line_heights.append(bbox[3] - bbox[1])

        total_h = sum(line_heights) + LINE_SPACING * (len(wrapped) - 1)
        y = (TEXT_ZONE_H - total_h) // 2

        for i, line in enumerate(wrapped):
            bbox = draw.textbbox((0, 0), line, font=font)
            text_w = bbox[2] - bbox[0]
            x = (SIZE - text_w) // 2
            draw.text((x, y), line, font=font, fill=TEXT_COLOR)
            y += line_heights[i] + LINE_SPACING

        return np.array(img)

    return make_frame


def generate_video(
    audio_path: str,
    image_path: str,
    timed_lyrics: list[dict],
    output_path: str = "output.mp4",
):
    audio = AudioFileClip(audio_path)
    duration = audio.duration

    # static background image (top zone)
    bg_array = _prepare_background(image_path)
    bg_clip = ImageClip(bg_array).set_duration(duration)

    # dynamic text zone (bottom)
    text_frame_fn = _make_text_frame(timed_lyrics, duration)
    text_clip = VideoClip(text_frame_fn, duration=duration).set_position(("left", IMAGE_ZONE_H))

    # composite
    final = CompositeVideoClip(
        [bg_clip, text_clip],
        size=(SIZE, SIZE),
    ).set_audio(audio)

    final.write_videofile(
        output_path,
        fps=FPS,
        codec="libx264",
        audio_codec="aac",
        threads=4,
        logger=None,
    )
    print(f"\nVideo saved: {output_path}")
