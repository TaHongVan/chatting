from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, render_template, request, send_from_directory
from werkzeug.utils import secure_filename

from .services.audio_renderer import mux_audio, render_dialogue_audio
from .services.gemini_reader import read_chat_image
from .services.video_renderer import render_chat_video


bp = Blueprint("main", __name__)

ALLOWED_IMAGES = {".jpg", ".jpeg", ".png", ".webp"}


@bp.get("/")
def index():
    return render_template("index.html")


@bp.post("/api/upload-background")
def upload_background():
    file = request.files.get("background")
    if not file or not file.filename:
        return jsonify({"error": "Chua co file nen."}), 400

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_IMAGES:
        return jsonify({"error": "Chi ho tro JPG, PNG, WEBP."}), 400

    filename = f"{uuid4().hex}_{secure_filename(file.filename)}"
    path = current_app.config["UPLOAD_DIR"] / filename
    file.save(path)
    return jsonify({"filename": filename, "url": f"/uploads/{filename}"})


@bp.post("/api/read-chat-image")
def read_chat_from_image():
    file = request.files.get("chatImage")
    if not file or not file.filename:
        return jsonify({"error": "Chua co anh chat."}), 400

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_IMAGES:
        return jsonify({"error": "Chi ho tro JPG, PNG, WEBP."}), 400

    filename = f"chat_read_{uuid4().hex}_{secure_filename(file.filename)}"
    path = current_app.config["UPLOAD_DIR"] / filename
    file.save(path)

    try:
        result = read_chat_image(path)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(result)


@bp.post("/api/render")
def render_video():
    payload = request.get_json(silent=True) or {}
    messages = payload.get("messages") or []
    background = payload.get("background")
    voice_settings = payload.get("voiceSettings") or {}

    if not messages:
        return jsonify({"error": "Can it nhat 1 dong chat."}), 400

    background_path = None
    if background:
        candidate = (current_app.config["UPLOAD_DIR"] / Path(background).name).resolve()
        upload_root = current_app.config["UPLOAD_DIR"].resolve()
        if upload_root in candidate.parents and candidate.exists():
            background_path = candidate

    output_name = f"chat_video_{uuid4().hex}.mp4"
    output_path = current_app.config["OUTPUT_DIR"] / output_name
    narration_enabled = bool(payload.get("narration"))
    render_path = output_path
    audio_path = None
    silent_path = None

    try:
        if narration_enabled:
            silent_path = current_app.config["OUTPUT_DIR"] / f"silent_{output_name}"
            audio_path = current_app.config["OUTPUT_DIR"] / f"{Path(output_name).stem}.wav"
            render_path = silent_path

        render_chat_video(
            messages=messages,
            output_path=render_path,
            background_path=background_path,
            width=int(payload.get("width") or 720),
            height=int(payload.get("height") or 1280),
            fps=int(payload.get("fps") or 15),
            tail_seconds=float(payload.get("tailSeconds") or 1.2),
        )

        audio_meta = None
        if narration_enabled:
            audio_meta = render_dialogue_audio(messages, audio_path, voice_settings=voice_settings)
            mux_audio(silent_path, audio_path, output_path)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 400
    finally:
        for temp_path in (silent_path, audio_path):
            if temp_path and temp_path.exists():
                temp_path.unlink(missing_ok=True)

    response = {"url": f"/outputs/{output_name}", "filename": output_name}
    if narration_enabled and audio_meta:
        response["audio"] = audio_meta
    return jsonify(response)


@bp.get("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(current_app.config["UPLOAD_DIR"], filename)


@bp.get("/outputs/<path:filename>")
def output_file(filename):
    return send_from_directory(current_app.config["OUTPUT_DIR"], filename, as_attachment=False)
