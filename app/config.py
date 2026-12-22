from os import getenv
from dotenv import load_dotenv

load_dotenv()
JWT_SECRET = getenv("JWT_SECRET", "")
if len(JWT_SECRET) < 32:
    raise ValueError("Set a random JWT_SECRET in .env (at least 32 characters)")
DATABASE_URL = getenv("DATABASE_URL", "sqlite:///twiggy.db").replace("postgresql://", "postgresql+psycopg://", 1)
PUBLIC_URL = getenv("PUBLIC_URL", "http://localhost:8000").rstrip("/")
LLM_BASE_URL = getenv("LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai").rstrip("/")
LLM_MODEL = getenv("LLM_MODEL", "gemini-3.5-flash-lite")
LLM_API_KEY = getenv("LLM_API_KEY")
SECONDS_PER_STAGE = max(1, int(getenv("SECONDS_PER_STAGE", "15")))
HIGH_VALUE = 2000
