from __future__ import annotations

import base64
import importlib.util
import json
import math
import os
import sys
import subprocess
import tempfile
import urllib.error
import urllib.request
import wave
from pathlib import Path

import imageio_ffmpeg


TTS_MODEL = "gemini-3.1-flash-tts-preview"
SAMPLE_RATE = 24000
SAMPLE_WIDTH = 2
CHANNELS = 1
VOICE_POOL = [
    "Kore",
    "Puck",
    "Zephyr",
    "Charon",
    "Fenrir",
    "Leda",
    "Orus",
    "Aoede",
    "Callirrhoe",
    "Autonoe",
    "Enceladus",
    "Iapetus",
    "Umbriel",
    "Algieba",
    "Despina",
    "Erinome",
]
TONE_PRESETS = {
    "natural": "natural, friendly, conversational",
    "warm": "warm, caring, gentle",
    "cheerful": "cheerful, bright, upbeat",
    "calm": "calm, slow, reassuring",
    "serious": "serious, clear, professional",
    "excited": "excited, energetic, expressive",
    "soft": "soft, intimate, slightly quiet",
    "sales": "confident, persuasive, helpful, like a Vietnamese sales consultant",
}


def render_dialogue_audio(messages: list[dict], output_path: Path, voice_settings: dict | None = None) -> dict:
    provider = os.environ.get("TTS_PROVIDER", "").strip().lower()
    if not provider:
        provider = "omnivoice" if _omnivoice_repo_root().exists() else "gemini"
    if provider in {"omni", "omnivoice"}:
        return _render_dialogue_audio_omnivoice(messages, output_path, voice_settings)
    return _render_dialogue_audio_gemini(messages, output_path, voice_settings)


def _render_dialogue_audio_gemini(messages: list[dict], output_path: Path, voice_settings: dict | None = None) -> dict:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Thieu GEMINI_API_KEY de tao giong doc.")

    model = os.environ.get("GEMINI_TTS_MODEL", TTS_MODEL).strip() or TTS_MODEL
    speech_items = _speech_items(messages)
    if not speech_items:
        raise RuntimeError("Khong co tin nhan de doc.")

    voice_settings = voice_settings or {}
    speaker_voices = _assign_voices(speech_items, voice_settings)
    speaker_styles = _assign_styles(speech_items, voice_settings)
    pcm = bytearray()

    for item in speech_items:
        target_sample = int(item["start"] * SAMPLE_RATE)
        current_sample = len(pcm) // SAMPLE_WIDTH
        if target_sample > current_sample:
            pcm.extend(b"\x00" * (target_sample - current_sample) * SAMPLE_WIDTH)

        voice_name = speaker_voices[item["speakerName"]]
        style = speaker_styles[item["speakerName"]]
        pcm.extend(_generate_line_pcm(api_key, model, item["speakerName"], voice_name, style, item["text"]))

    with wave.open(str(output_path), "wb") as wav:
        wav.setnchannels(CHANNELS)
        wav.setsampwidth(SAMPLE_WIDTH)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(bytes(pcm))

    duration = len(pcm) / (SAMPLE_RATE * SAMPLE_WIDTH)
    return {"duration": duration, "provider": "gemini", "model": model, "voices": speaker_voices, "styles": speaker_styles}


def _render_dialogue_audio_omnivoice(messages: list[dict], output_path: Path, voice_settings: dict | None = None) -> dict:
    speech_items = _speech_items(messages)
    if not speech_items:
        raise RuntimeError("Khong co tin nhan de doc.")

    voice_settings = voice_settings or {}
    speaker_styles = _assign_styles(speech_items, voice_settings)
    model = os.environ.get("OMNIVOICE_MODEL", "k2-fsa/OmniVoice").strip() or "k2-fsa/OmniVoice"
    pcm = bytearray()

    with tempfile.TemporaryDirectory(prefix="omnivoice_", dir=str(output_path.parent)) as temp_dir:
        temp_root = Path(temp_dir)
        for index, item in enumerate(speech_items):
            target_sample = int(item["start"] * SAMPLE_RATE)
            current_sample = len(pcm) // SAMPLE_WIDTH
            if target_sample > current_sample:
                pcm.extend(b"\x00" * (target_sample - current_sample) * SAMPLE_WIDTH)

            line_path = temp_root / f"line_{index:04d}.wav"
            config = voice_settings.get(item["speakerName"]) or {}
            _generate_omnivoice_line_wav(
                model=model,
                speaker=item["speakerName"],
                style=speaker_styles[item["speakerName"]],
                text=item["text"],
                output_path=line_path,
                config=config,
            )
            pcm.extend(_read_mono_pcm16(line_path))
            pcm.extend(_silence_pcm(0.18))

    with wave.open(str(output_path), "wb") as wav:
        wav.setnchannels(CHANNELS)
        wav.setsampwidth(SAMPLE_WIDTH)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(bytes(pcm))

    duration = len(pcm) / (SAMPLE_RATE * SAMPLE_WIDTH)
    return {"duration": duration, "provider": "omnivoice", "model": model, "styles": speaker_styles}


def mux_audio(video_path: Path, audio_path: Path, output_path: Path) -> None:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg,
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        str(output_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Khong ghep duoc audio vao video: {result.stderr.strip()}")


def _speech_items(messages: list[dict]) -> list[dict]:
    items = []
    speaker_names: dict[str, str] = {}
    for index, item in enumerate(messages):
        if str(item.get("type", "message")).lower() != "message":
            continue
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        speaker_name = str(item.get("speakerName") or item.get("speaker") or f"Nguoi {index + 1}").strip()
        if speaker_name in {"left", "right"}:
            side = speaker_name
            speaker_name = speaker_names.setdefault(side, "Nguoi ben trai" if side == "left" else "Nguoi ben phai")
        items.append(
            {
                "speakerName": speaker_name,
                "text": text,
                "start": max(0.0, float(item.get("start", index * 1.2) or 0)),
            }
        )
    return sorted(items, key=lambda item: item["start"])


def _assign_voices(items: list[dict], voice_settings: dict) -> dict[str, str]:
    voices = {}
    for item in items:
        speaker = item["speakerName"]
        if speaker not in voices:
            requested = str((voice_settings.get(speaker) or {}).get("voice", "")).strip()
            voices[speaker] = requested if requested in VOICE_POOL else VOICE_POOL[len(voices) % len(VOICE_POOL)]
    return voices


def _assign_styles(items: list[dict], voice_settings: dict) -> dict[str, str]:
    styles = {}
    for item in items:
        speaker = item["speakerName"]
        if speaker in styles:
            continue
        config = voice_settings.get(speaker) or {}
        tone_key = str(config.get("tone", "natural")).strip()
        custom_style = str(config.get("style", "")).strip()
        preset = TONE_PRESETS.get(tone_key, TONE_PRESETS["natural"])
        styles[speaker] = f"{preset}. {custom_style}".strip()
    return styles


def _generate_line_pcm(api_key: str, model: str, speaker: str, voice_name: str, style: str, text: str) -> bytes:
    prompt = (
        f"Read this Vietnamese chat message with this delivery style: {style}. "
        "Only speak the message content, do not say the speaker name.\n"
        f"{speaker}: {text}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {
                        "voiceName": voice_name,
                    }
                }
            },
        },
    }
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
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gemini TTS loi {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Khong ket noi duoc Gemini TTS: {exc.reason}") from exc

    parts = raw.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    audio = next((part.get("inlineData") or part.get("inline_data") for part in parts if part.get("inlineData") or part.get("inline_data")), None)
    if not audio or not audio.get("data"):
        raise RuntimeError("Gemini TTS khong tra ve audio.")
    pcm = base64.b64decode(audio["data"])
    return _pad_audio(pcm, 0.18)


def _pad_audio(pcm: bytes, seconds: float) -> bytes:
    return pcm + _silence_pcm(seconds)


def _silence_pcm(seconds: float) -> bytes:
    silence_samples = math.ceil(seconds * SAMPLE_RATE)
    return b"\x00" * silence_samples * SAMPLE_WIDTH


def _generate_omnivoice_line_wav(
    model: str,
    speaker: str,
    style: str,
    text: str,
    output_path: Path,
    config: dict,
) -> None:
    prompt = str(text).strip()
    command = [
        sys.executable,
        "-m",
        "omnivoice.cli.infer",
        "--model",
        model,
        "--text",
        prompt,
        "--output",
        str(output_path),
        "--num_step",
        os.environ.get("OMNIVOICE_NUM_STEP", "16").strip() or "16",
        "--speed",
        os.environ.get("OMNIVOICE_SPEED", "1.0").strip() or "1.0",
    ]

    device = os.environ.get("OMNIVOICE_DEVICE", "").strip()
    language = os.environ.get("OMNIVOICE_LANGUAGE", "vi").strip()
    ref_audio = str(config.get("refAudio") or os.environ.get(f"OMNIVOICE_REF_AUDIO_{_env_key(speaker)}", "")).strip()
    ref_text = str(config.get("refText") or os.environ.get(f"OMNIVOICE_REF_TEXT_{_env_key(speaker)}", "")).strip()
    instruct = str(config.get("instruct") or style).strip()

    if device:
        command.extend(["--device", device])
    if language:
        command.extend(["--language", language])
    if ref_audio:
        command.extend(["--ref_audio", ref_audio])
    if ref_text:
        command.extend(["--ref_text", ref_text])
    if instruct:
        command.extend(["--instruct", instruct])

    env = os.environ.copy()
    ffmpeg_dir = str(Path(imageio_ffmpeg.get_ffmpeg_exe()).parent)
    env["PATH"] = ffmpeg_dir if not env.get("PATH") else f"{ffmpeg_dir}{os.pathsep}{env['PATH']}"
    repo_root = _omnivoice_repo_root()
    if repo_root.exists():
        package_root = repo_root / "omnivoice"
        if not package_root.exists():
            raise RuntimeError(
                f"Tim thay folder OmniVoice tai {repo_root}, nhung thieu package omnivoice/. "
                "Neu dang chay tren Colab, clone/cai OmniVoice lai bang lenh trong COLAB_BACKEND.md."
            )
        current_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(repo_root) if not current_pythonpath else f"{repo_root}{os.pathsep}{current_pythonpath}"
    elif importlib.util.find_spec("omnivoice") is None:
        raise RuntimeError(
            "Chua cai OmniVoice vao Python runtime hien tai. "
            "Tren Colab hay chay: git clone https://github.com/k2-fsa/OmniVoice.git OmniVoice "
            "roi pip install -e OmniVoice, sau do restart Flask server."
        )

    result = subprocess.run(command, capture_output=True, text=True, env=env)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        if "No module named 'torch'" in detail:
            raise RuntimeError(
                "OmniVoice chua duoc cai day du: thieu torch. "
                "Chay lenh trong README phan 'Dung OmniVoice de doc hoi thoai nhan vat', "
                "roi restart server."
            )
        raise RuntimeError(f"OmniVoice TTS loi: {detail}")
    if not output_path.exists():
        raise RuntimeError("OmniVoice TTS khong tao duoc file audio.")


def _read_mono_pcm16(path: Path) -> bytes:
    try:
        with wave.open(str(path), "rb") as wav:
            channels = wav.getnchannels()
            sample_width = wav.getsampwidth()
            sample_rate = wav.getframerate()
            frames = wav.readframes(wav.getnframes())
        if channels == CHANNELS and sample_width == SAMPLE_WIDTH and sample_rate == SAMPLE_RATE:
            return frames
    except wave.Error:
        pass

    converted_path = path.with_name(f"{path.stem}_converted.wav")
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg,
        "-y",
        "-i",
        str(path),
        "-ac",
        str(CHANNELS),
        "-ar",
        str(SAMPLE_RATE),
        "-sample_fmt",
        "s16",
        str(converted_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Khong chuan hoa duoc audio OmniVoice: {result.stderr.strip()}")
    with wave.open(str(converted_path), "rb") as wav:
        frames = wav.readframes(wav.getnframes())
    return frames


def _env_key(value: str) -> str:
    return "".join(char if char.isalnum() else "_" for char in value.upper()).strip("_")


def _omnivoice_repo_root() -> Path:
    return Path(__file__).resolve().parents[2] / "OmniVoice"
