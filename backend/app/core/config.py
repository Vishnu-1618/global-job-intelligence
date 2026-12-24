from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, unquote
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "Global Job Intelligence & Personal Career Assistant"
    APP_ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = "dev-only-change-me-in-production-32chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    DATABASE_URL: str = "sqlite:///./global_jobs.db"
    REQUIRE_POSTGRES: bool = False
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    LLM_PROVIDER: str = "rule_based"  # rule_based | gemini | openai | groq | ollama | huggingface
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    HF_TOKEN: str = ""
    HF_MODEL: str = "Qwen/Qwen2.5-1.5B-Instruct"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    DEFAULT_JOB_AGE_DAYS: int = 15
    ENABLE_AUTO_SYNC: bool = False
    UPLOAD_DIR: str = "./uploads"
    MAX_UPLOAD_MB: int = 5

    # Optional authorized commercial job-board API keys
    ADZUNA_APP_ID: str = ""
    ADZUNA_APP_KEY: str = ""
    RAPIDAPI_KEY: str = ""

    # Shared secret for automated batch ingestion (POST /api/v1/sources/ingest-batch)
    INGEST_SECRET: str = ""

    @property
    def normalized_database_url(self) -> str:
        url = (self.DATABASE_URL or "").strip()
        if url.startswith("postgres://"):
            url = "postgresql+psycopg2://" + url[len("postgres://"):]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://"):]

        # Safely percent-encode special characters (e.g. '@') inside the password
        if url.startswith("postgresql") and "://" in url and "@" in url:
            scheme, rest = url.split("://", 1)
            userinfo, host_and_path = rest.rsplit("@", 1)
            if ":" in userinfo:
                user, raw_pass = userinfo.split(":", 1)
                safe_pass = quote(unquote(raw_pass), safe="")
                url = f"{scheme}://{user}:{safe_pass}@{host_and_path}"

        if url.startswith("postgresql") and ("supabase.co" in url or "pooler.supabase.com" in url) and "sslmode=" not in url:
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}sslmode=require"
        return url

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
