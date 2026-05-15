import os
import sys
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def _dotenv_candidates():
    candidates = [
        os.path.join(BASE_DIR, ".env"),
        os.path.join(os.getcwd(), ".env"),
    ]

    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(sys.executable)
        candidates.extend([
            os.path.join(exe_dir, ".env"),
            os.path.join(exe_dir, "_internal", ".env"),
            os.path.join(getattr(sys, "_MEIPASS", exe_dir), ".env"),
        ])

    seen = set()
    for candidate in candidates:
        normalized = os.path.abspath(candidate)
        if normalized not in seen:
            seen.add(normalized)
            yield normalized


for dotenv_path in _dotenv_candidates():
    if os.path.exists(dotenv_path):
        load_dotenv(dotenv_path=dotenv_path, override=False)
        break


def _resolve_database_url():
    raw = (os.getenv("DATABASE_URL") or "").strip()
    if raw:
        # SQLAlchemy 2.x prefers postgresql:// over legacy postgres://
        if raw.startswith("postgres://"):
            return "postgresql://" + raw[len("postgres://"):]
        return raw

    # Safe local fallback so packaged backend can boot even when DATABASE_URL is absent.
    return f"sqlite:///{os.path.join(BASE_DIR, 's_tracer_local.db')}"


def _safe_int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return int(default)
    try:
        return int(str(raw).strip())
    except (TypeError, ValueError):
        return int(default)


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', os.urandom(24).hex())
    DEBUG = False
    TESTING = False

    PORT = _safe_int_env("PORT", 8080)
    BASE_DIR = BASE_DIR

    if os.getenv('RENDER'):
        UPLOAD_FOLDER = '/tmp/uploads'
        OUTPUT_FOLDER = '/tmp/outputs'
    else:
        UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
        OUTPUT_FOLDER = os.path.join(BASE_DIR, 'outputs')

    MAX_CONTENT_LENGTH = _safe_int_env("MAX_CONTENT_LENGTH", 100 * 1024 * 1024)
    ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'xls', 'geojson', 'json'}

    CORS_ORIGINS = os.getenv('CORS_ORIGINS', '*').split(',')

    USE_S3 = os.getenv('USE_S3', 'false').lower() == 'true'
    AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID')
    AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY')
    S3_BUCKET_NAME = os.getenv('S3_BUCKET_NAME')
    S3_REGION = os.getenv('S3_REGION', 'us-east-1')
    CLOUDINARY_URL = os.getenv('CLOUDINARY_URL')

    SQLALCHEMY_DATABASE_URI = _resolve_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "pool_size": 10,
        "max_overflow": 20,
    }

    CELL_SITE_MIN_SAMPLES = _safe_int_env("CELL_SITE_MIN_SAMPLES", 30)
    CELL_SITE_BIN_SIZE = _safe_int_env("CELL_SITE_BIN_SIZE", 5)

    @staticmethod
    def init_app():
        for folder in [Config.UPLOAD_FOLDER, Config.OUTPUT_FOLDER]:
            already_exists = os.path.isdir(folder)
            os.makedirs(folder, exist_ok=True)
            if not already_exists:
                print(f"Created directory: {folder}")


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


class RenderConfig(ProductionConfig):
    pass


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'render': RenderConfig,
    'default': DevelopmentConfig
}
