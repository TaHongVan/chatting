from pathlib import Path

from flask import Flask

from .config import load_local_env


BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"


def create_app():
    load_local_env(BASE_DIR)

    app = Flask(__name__)
    app.config["UPLOAD_DIR"] = UPLOAD_DIR
    app.config["OUTPUT_DIR"] = OUTPUT_DIR
    app.config["MAX_CONTENT_LENGTH"] = 24 * 1024 * 1024

    UPLOAD_DIR.mkdir(exist_ok=True)
    OUTPUT_DIR.mkdir(exist_ok=True)

    from .routes import bp

    app.register_blueprint(bp)
    return app
