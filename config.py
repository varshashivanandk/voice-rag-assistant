import os

from dotenv import load_dotenv

load_dotenv()

APP_VERSION = "1.0.0"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def env_int(name, default):
    return int(os.environ.get(name, default))


def env_float(name, default):
    return float(os.environ.get(name, default))


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


# Storage
DATA_DIR = os.environ.get("RAG_DATA_DIR", os.path.join(BASE_DIR, "data"))
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
CHROMA_DIR = os.path.join(DATA_DIR, "chroma")
DB_PATH = os.path.join(DATA_DIR, "metadata.db")
ANALYTICS_DB_PATH = os.path.join(DATA_DIR, "analytics.db")

ALLOWED_EXTENSIONS = {"pdf", "docx", "txt", "csv"}
MAX_UPLOAD_MB = env_int("MAX_UPLOAD_MB", 25)

# Chunking
CHUNK_SIZE = env_int("CHUNK_SIZE", 800)
CHUNK_OVERLAP = env_int("CHUNK_OVERLAP", 120)

# Retrieval
TOP_K = env_int("TOP_K", 5)
MIN_SCORE = env_float("MIN_SCORE", 0.45)
LEXICAL_WEIGHT = env_float("LEXICAL_WEIGHT", 0.10)     # ordering bonus for query-word overlap
RELATIVE_CUTOFF = env_float("RELATIVE_CUTOFF", 0.30)   # drop chunks this far below the best match

# Confidence levels (best cosine score)
HIGH_CONFIDENCE = env_float("HIGH_CONFIDENCE", 0.65)
MEDIUM_CONFIDENCE = env_float("MEDIUM_CONFIDENCE", 0.55)
MIN_GROUNDED_RATIO = env_float("MIN_GROUNDED_RATIO", 0.5)

# LLM
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")

# Conversation memory
SESSION_TTL_MINUTES = env_int("SESSION_TTL_MINUTES", 120)
MAX_SESSIONS = env_int("MAX_SESSIONS", 500)

# Analytics and knowledge gaps
GAP_MIN_QUERIES = env_int("GAP_MIN_QUERIES", 2)
GAP_SIMILARITY = env_float("GAP_SIMILARITY", 0.5)

# Server
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")
CORS_ORIGINS = [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
RATE_LIMIT_PER_MIN = env_int("RATE_LIMIT_PER_MIN", 30)
TRUST_PROXY = env_bool("TRUST_PROXY", False)
SEED_SAMPLE_DOCS = env_bool("SEED_SAMPLE_DOCS", False)

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(CHROMA_DIR, exist_ok=True)
