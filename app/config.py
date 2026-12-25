from os import getenv
from dotenv import load_dotenv

load_dotenv()
JWT_SECRET = getenv("JWT_SECRET", "")
if len(JWT_SECRET) < 32:
    raise ValueError("Set a random JWT_SECRET in .env (at least 32 characters)")
DATABASE_URL = getenv("DATABASE_URL", "sqlite:///twiggy.db").replace("postgresql://", "postgresql+psycopg://", 1)
PUBLIC_URL = (getenv("PUBLIC_URL") or getenv("RENDER_EXTERNAL_URL") or "http://localhost:8000").rstrip("/")
LLM_BASE_URL = getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai").rstrip("/")
LLM_MODEL = getenv("LLM_MODEL", "gemini-3.5-flash-lite")
LLM_API_KEY = getenv("LLM_API_KEY")
SECONDS_PER_STAGE = max(1, int(getenv("SECONDS_PER_STAGE", "15")))
HIGH_VALUE = 2000

REDIS_URL = getenv("REDIS_URL", "")
PRODUCTION = getenv("APP_ENV", "local") == "production"
EVAL_ENABLED = getenv("EVAL_ENABLED", "0" if PRODUCTION else "1") == "1"
EVAL_ADMIN_KEY = getenv("EVAL_ADMIN_KEY", "")

# A separate, rate-limited profile-only simulator for the contest's public grader.
# Private installations keep the keyed evaluation route unless explicitly opted in.
JUDGE_MODE = getenv("JUDGE_MODE", "public" if (
    getenv("RENDER_EXTERNAL_URL", "").rstrip("/") == "https://twiggy-genie-ymhs.onrender.com"
    and getenv("REQUIRE_ORGANIZER") == "1" and PRODUCTION
) else "standard")
