from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import urllib.error
import urllib.request
from pathlib import Path


DEFAULT_MODEL = "gemini-omni"
FALLBACK_MODEL = "gemini-3.5-flash"


def read_chat_image(image_path: Path) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Thieu GEMINI_API_KEY. Hay set bien moi truong roi restart server.")

    configured_model = os.environ.get("GEMINI_MODEL", "").strip()
    model = configured_model or DEFAULT_MODEL
    mime_type = mimetypes.guess_type(image_path.name)[0] or "image/png"
    image_data = base64.b64encode(image_path.read_bytes()).decode("utf-8")

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": _prompt()},
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": image_data,
                        }
                    },
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.1,
            "response_mime_type": "application/json",
        },
    }

    raw, actual_model = _generate_content(api_key, model, payload, allow_fallback=not configured_model)

    text = _extract_text(raw)
    parsed = _parse_json(text)
    messages = _normalize_messages(parsed.get("messages", []))
    return {
        "model": actual_model,
        "messages": messages,
        "prompt": _messages_to_prompt(messages),
        "rawText": text,
    }


def _generate_content(api_key: str, model: str, payload: dict, allow_fallback: bool) -> tuple[dict, str]:
    try:
        return _post_generate_content(api_key, model, payload), model
    except RuntimeError:
        if not allow_fallback or model == FALLBACK_MODEL:
            raise
        return _post_generate_content(api_key, FALLBACK_MODEL, payload), FALLBACK_MODEL


def _post_generate_content(api_key: str, model: str, payload: dict) -> dict:
    request = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gemini API loi {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Khong ket noi duoc Gemini API: {exc.reason}") from exc


def _prompt() -> str:
    return (
        "Doc anh chup man hinh chat tieng Viet. Hay trich xuat cuoc tro chuyen giua 2 nguoi. "
        "Tra ve JSON hop le, khong markdown, dung schema: "
        '{"messages":[{"speaker":"ten_nguoi_noi","side":"left|right","text":"noi_dung","type":"message|typing|seen","duration":2.8}]}. '
        "Neu bong chat nam ben trai thi side=left, ben phai thi side=right. "
        "Giu nguyen emoji va dau tieng Viet. Bo qua chu trang tri/nen khong phai tin nhan. "
        "Neu thay trang thai dang go thi type=typing. Neu thay da xem/seen thi type=seen."
    )


def _extract_text(response: dict) -> str:
    candidates = response.get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini khong tra ve noi dung.")
    parts = candidates[0].get("content", {}).get("parts") or []
    text_parts = [part.get("text", "") for part in parts if part.get("text")]
    text = "\n".join(text_parts).strip()
    if not text:
        raise RuntimeError("Gemini tra ve rong.")
    return text


def _parse_json(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if not match:
            raise RuntimeError("Khong doc duoc JSON tu Gemini.")
        return json.loads(match.group(0))


def _normalize_messages(messages: list[dict]) -> list[dict]:
    normalized = []
    current_time = 0.0
    speaker_sides: dict[str, str] = {}
    for index, item in enumerate(messages):
        text = str(item.get("text", "")).strip()
        item_type = str(item.get("type", "message")).lower()
        if item_type not in {"message", "typing", "seen"}:
            item_type = "message"
        if not text and item_type == "message":
            continue

        speaker_name = str(item.get("speaker", f"Nguoi {index + 1}")).strip()
        side = _resolve_side(speaker_name, str(item.get("side", "")).lower(), speaker_sides)

        duration = float(item.get("duration") or (5 if item_type == "typing" else 2.8))
        normalized.append(
            {
                "type": item_type,
                "speaker": side,
                "speakerName": speaker_name,
                "start": round(current_time, 1),
                "duration": max(0.2, duration),
                "text": text or ("Dang go..." if item_type == "typing" else "Da xem"),
            }
        )
        current_time += 1.2 if item_type == "message" else duration
    return normalized


def _resolve_side(speaker_name: str, side: str, speaker_sides: dict[str, str]) -> str:
    if side in {"left", "right"}:
        speaker_sides.setdefault(speaker_name.lower(), side)
        return side

    key = speaker_name.lower()
    if key not in speaker_sides:
        speaker_sides[key] = "left" if len(speaker_sides) == 0 else "right"
    return speaker_sides[key]


def _messages_to_prompt(messages: list[dict]) -> str:
    lines = []
    for item in messages:
        speaker = item.get("speakerName") or item.get("speaker") or "Nguoi noi"
        lines.append(f'{item["start"]:.1f} | {speaker} | {item["text"]}')
    return "\n".join(lines)
