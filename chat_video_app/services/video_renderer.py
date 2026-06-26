from __future__ import annotations

import math
from pathlib import Path
from functools import lru_cache

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


LEFT_COLOR = (244, 244, 248, 255)
RIGHT_COLOR = (33, 133, 255, 255)
TEXT_DARK = (39, 45, 58, 255)
TEXT_LIGHT = (255, 255, 255, 255)


def render_chat_video(
    messages: list[dict],
    output_path: Path,
    background_path: Path | None = None,
    width: int = 720,
    height: int = 1280,
    fps: int = 15,
    tail_seconds: float = 1.2,
) -> None:
    normalized = _normalize_messages(messages)
    duration = max(item["start"] + item["duration"] for item in normalized) + tail_seconds
    frame_count = max(1, math.ceil(duration * fps))

    base = _make_background(background_path, width, height)
    writer = imageio.get_writer(
        output_path,
        fps=fps,
        codec="libx264",
        quality=7,
        macro_block_size=1,
        ffmpeg_params=["-preset", "ultrafast", "-crf", "26", "-pix_fmt", "yuv420p"],
    )
    frame_cache: dict[tuple, np.ndarray] = {}
    try:
        for frame_index in range(frame_count):
            timestamp = frame_index / fps
            cache_key = _frame_cache_key(normalized, timestamp)
            if cache_key in frame_cache:
                writer.append_data(frame_cache[cache_key])
                continue

            frame = base.copy()
            _draw_chat_frame(frame, normalized, timestamp)
            frame_array = np.asarray(frame.convert("RGB"))
            if cache_key is not None:
                frame_cache[cache_key] = frame_array
            writer.append_data(frame_array)
    finally:
        writer.close()


def _normalize_messages(messages: list[dict]) -> list[dict]:
    output = []
    speaker_sides: dict[str, str] = {}
    for index, item in enumerate(messages):
        item_type = str(item.get("type", "message")).lower()
        text = str(item.get("text", "")).strip()
        if not text and item_type == "message":
            continue
        speaker = str(item.get("speaker", item.get("speakerName", ""))).strip()
        side = _resolve_speaker_side(speaker, speaker_sides)
        duration = item.get("duration", item.get("hold", 2.8))
        output.append(
            {
                "id": index,
                "type": item_type if item_type in {"message", "typing", "seen"} else "message",
                "text": text,
                "side": side,
                "speakerName": str(item.get("speakerName", speaker)).strip(),
                "start": max(0.0, float(item.get("start", index * 1.15) or 0)),
                "duration": max(0.2, float(duration or 2.8)),
            }
        )
    if not output:
        output.append(
            {
                "id": 0,
                "type": "message",
                "text": "Hay nhap noi dung chat",
                "side": "left",
                "start": 0.0,
                "duration": 2.0,
            }
        )
    return output


def _resolve_speaker_side(speaker: str, speaker_sides: dict[str, str]) -> str:
    value = speaker.lower()
    if value in {"right", "blue", "phai", "ben phai"}:
        return "right"
    if value in {"left", "white", "trai", "ben trai"}:
        return "left"
    if not value:
        return "left"
    if value not in speaker_sides:
        speaker_sides[value] = "left" if len(speaker_sides) == 0 else "right"
    return speaker_sides[value]


def _frame_cache_key(messages: list[dict], timestamp: float) -> tuple | None:
    visible = []
    for item in messages:
        active_message = item["type"] == "message" and item["start"] <= timestamp
        active_effect = item["type"] in {"typing", "seen"} and item["start"] <= timestamp < item["start"] + item["duration"]
        if not active_message and not active_effect:
            continue
        if item["type"] == "typing":
            return None
        if timestamp - item["start"] < 0.35:
            return None
        visible.append(item["id"])
    return ("static", tuple(visible))


def _make_background(background_path: Path | None, width: int, height: int) -> Image.Image:
    if background_path and background_path.exists():
        image = Image.open(background_path).convert("RGB")
        scale = max(width / image.width, height / image.height)
        resized = image.resize((math.ceil(image.width * scale), math.ceil(image.height * scale)))
        left = (resized.width - width) // 2
        top = (resized.height - height) // 2
        image = resized.crop((left, top, left + width, top + height)).convert("RGBA")
    else:
        image = Image.new("RGBA", (width, height), (128, 110, 238, 255))
        draw = ImageDraw.Draw(image)
        for y in range(height):
            ratio = y / max(1, height - 1)
            r = int(104 + 60 * ratio)
            g = int(126 - 34 * ratio)
            b = int(238 - 12 * ratio)
            draw.line([(0, y), (width, y)], fill=(r, g, b, 255))

    overlay = Image.new("RGBA", (width, height), (18, 20, 38, 45))
    return Image.alpha_composite(image, overlay)


def _draw_chat_frame(frame: Image.Image, messages: list[dict], timestamp: float) -> None:
    draw = ImageDraw.Draw(frame)
    width, height = frame.size
    font = _font(30)
    small_font = _font(22)
    visible = []
    for item in messages:
        if item["type"] == "message" and item["start"] <= timestamp:
            visible.append(item)
        elif item["type"] in {"typing", "seen"} and item["start"] <= timestamp < item["start"] + item["duration"]:
            visible.append(item)

    top_padding = 56
    bottom_padding = 96
    blocks = []
    total_h = 0
    for item in visible:
        alpha = _appear_alpha(timestamp - item["start"])
        if item["type"] == "seen":
            wrapped = _wrap_text(item["text"] or "Da xem", small_font, int(width * 0.66))
            block_h = len(wrapped) * 28 + 10
        elif item["type"] == "typing":
            wrapped = []
            block_h = 58
        else:
            wrapped = _wrap_text(item["text"], font, int(width * 0.58))
            block_h = len(wrapped) * 40 + 34
        blocks.append((item, wrapped, block_h, alpha))
        total_h += block_h + 18

    viewport_h = height - top_padding - bottom_padding
    scroll = max(0, total_h - viewport_h)
    y = top_padding - scroll

    for item, lines, bubble_h, alpha in blocks:
        top = y
        y += bubble_h + 18
        if top + bubble_h < 34 or top > height - 34:
            continue
        if item["type"] == "seen":
            _draw_status(draw, item, lines, small_font, width, top, alpha)
            continue
        if item["type"] == "typing":
            _draw_typing(frame, item, width, top, timestamp, alpha)
            draw = ImageDraw.Draw(frame)
            continue

        bubble_w = min(int(width * 0.64), max(_text_width(line, font) for line in lines) + 52)
        x = width - bubble_w - 34 if item["side"] == "right" else 34
        offset = int((1 - alpha) * (34 if item["side"] == "left" else -34))
        x += offset
        fill = RIGHT_COLOR if item["side"] == "right" else LEFT_COLOR
        text_fill = TEXT_LIGHT if item["side"] == "right" else TEXT_DARK

        bubble_layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
        bubble_draw = ImageDraw.Draw(bubble_layer)
        shadow_box = (x, top + 5, x + bubble_w, top + bubble_h + 5)
        bubble_draw.rounded_rectangle(shadow_box, radius=26, fill=(0, 0, 0, int(55 * alpha)))
        bubble_layer = bubble_layer.filter(ImageFilter.GaussianBlur(7))
        frame.alpha_composite(bubble_layer)

        draw = ImageDraw.Draw(frame)
        color = (*fill[:3], int(fill[3] * alpha))
        draw.rounded_rectangle((x, top, x + bubble_w, top + bubble_h), radius=26, fill=color)
        text_y = top + 17
        for line in lines:
            draw.text((x + 26, text_y), line, font=font, fill=(*text_fill[:3], int(255 * alpha)))
            text_y += 40

    if not visible:
        draw.text((34, height - 74), "Dang cho tin nhan...", font=small_font, fill=(255, 255, 255, 190))


def _draw_status(
    draw: ImageDraw.ImageDraw,
    item: dict,
    lines: list[str],
    font: ImageFont.FreeTypeFont,
    width: int,
    top: int,
    alpha: float,
) -> None:
    text_w = max(_text_width(line, font) for line in lines)
    x = width - text_w - 40 if item["side"] == "right" else 40
    fill = (255, 255, 255, int(210 * alpha))
    y = top
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += 28


def _draw_typing(frame: Image.Image, item: dict, width: int, top: int, timestamp: float, alpha: float) -> None:
    bubble_w = 92
    bubble_h = 50
    x = width - bubble_w - 34 if item["side"] == "right" else 34
    fill = RIGHT_COLOR if item["side"] == "right" else LEFT_COLOR

    bubble_layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    bubble_draw = ImageDraw.Draw(bubble_layer)
    bubble_draw.rounded_rectangle(
        (x, top + 5, x + bubble_w, top + bubble_h + 5),
        radius=25,
        fill=(0, 0, 0, int(55 * alpha)),
    )
    bubble_layer = bubble_layer.filter(ImageFilter.GaussianBlur(7))
    frame.alpha_composite(bubble_layer)

    draw = ImageDraw.Draw(frame)
    draw.rounded_rectangle((x, top, x + bubble_w, top + bubble_h), radius=25, fill=(*fill[:3], int(255 * alpha)))

    dot_color = (255, 255, 255) if item["side"] == "right" else (95, 103, 118)
    for index in range(3):
        phase = (timestamp * 3.2 + index * 0.55) % 1.8
        lift = -6 * max(0, math.sin(phase * math.pi))
        dot_alpha = int((105 + 120 * max(0, math.sin(phase * math.pi))) * alpha)
        cx = x + 30 + index * 17
        cy = top + 26 + lift
        draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), fill=(*dot_color, dot_alpha))


def _appear_alpha(age: float) -> float:
    if age <= 0:
        return 0.0
    if age >= 0.35:
        return 1.0
    value = age / 0.35
    return 1 - (1 - value) ** 3


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and _text_width(candidate, font) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines or [text]


def _text_width(text: str, font: ImageFont.FreeTypeFont) -> int:
    box = font.getbbox(text)
    return box[2] - box[0]


@lru_cache(maxsize=8)
def _font(size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()
