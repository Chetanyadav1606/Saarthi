"""
Application configuration using Pydantic Settings.
Loads environment variables from .env file.
"""

from typing import Optional
from pydantic import model_validator
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # --- App ---
    APP_NAME: str = "Saarthi"
    APP_ENV: str = "development"
    DEBUG: bool = True
    VERSION: str = "1.0.0"
    FRONTEND_URL: str = "http://localhost:3000"
    BACKEND_URL: str = "http://localhost:8000"

    # --- Server ---
    SERVER_HOST: str = "0.0.0.0"
    SERVER_PORT: int = 8000
    API_V1_STR: str = "/api/v1"
    # `| str` lets pydantic-settings skip JSON decoding so a comma-separated env value
    # reaches `_parse_cors_origins` instead of raising SettingsError.
    CORS_ORIGINS: list[str] | str = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:3002",
        "http://localhost:8000",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:3002",
        "http://192.168.0.104:3000",
        "http://192.168.0.104:3001",
    ]

    # --- Database ---
    DATABASE_URL: str = "postgresql+asyncpg://postgres:root@localhost:5432/saarthi"
    DATABASE_URL_SYNC: str = "postgresql://postgres:root@localhost:5432/saarthi"
    SQL_ECHO: bool = False

    # --- JWT ---
    JWT_SECRET_KEY: str = "change-this-in-production-use-a-strong-random-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # --- Google OAuth ---
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    # Local-only shortcut for the fake "dev-token" Google login. It must also
    # require APP_ENV=development; never enable it in a deployed environment.
    ALLOW_DEV_TOKEN: bool = False

    # --- File Uploads ---
    UPLOAD_DIR: str = "./storage/uploads"
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_FILE_TYPES: list = ["pdf", "jpg", "jpeg", "png", "webp", "tiff", "docx", "doc"]

    # --- Ollama (Phase 2+) ---
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "gemma4:e2b"
    OLLAMA_VISION_MODEL: str = "qwen3-vl:4b"
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 1000
    LLM_TIMEOUT: int = 60
    OLLAMA_PROBE_TIMEOUT: float = 1.5

    # --- Vector DB (Phase 2+) ---
    CHROMA_PERSIST_DIR: str = "./chroma_data"
    VECTOR_DB_TYPE: str = "chromadb"
    VECTOR_DB_PATH: str = "./storage/vector_db"
    QDRANT_URL: Optional[str] = None
    EMBEDDING_MODEL: str = "ollama"
    EMBEDDING_MODEL_NAME: str = "nomic-embed-text"
    VECTOR_CHUNK_SIZE: int = 1000
    VECTOR_CHUNK_OVERLAP: int = 200
    # Minimum relevance score floor for RAG retrieval (Rule A-25).
    # Results below this threshold return a fallback "not found" response instead of low-score citations.
    RAG_MIN_RELEVANCE_SCORE: float = 0.25

    # --- OCR & Extraction (Two-Stage Pipeline) ---
    TESSERACT_PATH: Optional[str] = None
    ENABLE_OCR: bool = True
    OCR_LANGUAGE: str = "eng+hin"
    OCR_DEBUG_ENABLED: bool = False
    OCR_DEBUG_DIR: str = "./storage/ocr_debug"
    OCR_ENGINE: str = "glm-ocr"
    OCR_MODEL: str = "glm-ocr:q8_0"
    EXTRACTOR_LLM: str = "qwen2.5:1.5b"
    MAX_IMAGE_DIM: int = 1024
    # Tier 0: read a born-digital PDF's own text layer instead of OCR-ing it.
    # No effect on scans (they have no text layer and fall through to OCR).
    PDF_TEXT_LAYER_ENABLED: bool = True

    # --- Razorpay Payment Gateway ---
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    # The mock-signature bypass is local-only; production must use live HMAC
    # verification. Keep this false unless the local mock checkout is needed.
    RAZORPAY_TEST_MODE: bool = False
    # The demo enrollment shortcut (payment alone -> ENROLLED) is deliberately
    # separate from test-mode signatures and is only valid in development.
    PAYMENT_DEMO_MODE: bool = False

    # --- VLM ---
    VLM_ENABLED: bool = True
    VLM_PROVIDER: str = "ollama"

    # --- S3 ---
    USE_S3: bool = False
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_S3_BUCKET: str = "saarthi-uploads"
    AWS_S3_REGION: str = "us-east-1"

    # --- Redis ---
    REDIS_URL: str = "redis://localhost:6379"
    REDIS_CACHE_TTL: int = 3600

    # --- Rate Limiting & Proxies (W2-07 / S9) ---
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_MAX_REQUESTS: int = 200
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    TRUSTED_PROXIES: list[str] = ["127.0.0.1", "::1"]

    # --- Health probes ---
    HEALTH_PROBE_TIMEOUT_SECONDS: float = 3.0

    # --- Email (password reset, notifications) ---
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@localhost"
    SMTP_USE_TLS: bool = True
    PASSWORD_RESET_TOKEN_HOURS: int = 24

    # --- Logging ---
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = "./logs"
    LOG_FILE: str = "app.log"
    LOG_FORMAT: str = "json"

    # --- Sentry ---
    SENTRY_DSN: Optional[str] = None
    SENTRY_TRACES_SAMPLE_RATE: float = 0.1

    # --- Feature Flags ---
    ENABLE_ADMIN_DASHBOARD: bool = True
    ENABLE_ESCALATION_AGENT: bool = True
    ENABLE_DOCUMENT_VERIFICATION: bool = True
    ENABLE_RAG_SEARCH: bool = True
    ENABLE_VECTOR_DB: bool = True

    # --- LangGraph ---
    LANGGRAPH_DEBUG: bool = False
    AGENT_TIMEOUT: int = 30
    MAX_AGENT_ITERATIONS: int = 5

    # --- Performance & Profiling ---
    SQL_QUERY_COUNT: bool = False

    @model_validator(mode="before")
    @classmethod
    def _parse_cors_origins(cls, data):
        """Allow CORS_ORIGINS to be provided as a comma-separated string or list."""
        if isinstance(data, dict):
            raw = data.get("CORS_ORIGINS")
            if isinstance(raw, str):
                origins = [o.strip() for o in raw.split(",") if o.strip()]
                data["CORS_ORIGINS"] = origins
        return data

    @model_validator(mode="after")
    def _validate_security_and_config(self):
        """Fail closed if insecure or local-only configurations leak into production."""
        env = (self.APP_ENV or "").strip().lower()

        # Normalise CORS_ORIGINS if string
        if isinstance(self.CORS_ORIGINS, str):
            self.CORS_ORIGINS = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

        if env != "development":
            # 1. JWT secret key must not be default, empty, or too short
            default_secret = "change-this-in-production-use-a-strong-random-key"
            if not self.JWT_SECRET_KEY or self.JWT_SECRET_KEY.strip() == default_secret:
                raise ValueError("JWT_SECRET_KEY must be changed from the default value outside development")
            if len(self.JWT_SECRET_KEY.strip()) < 16:
                raise ValueError("JWT_SECRET_KEY must be at least 16 characters outside development")

            # 2. Access token expiry must be bounded (default 60m, must be 1-1440m)
            if self.JWT_ACCESS_TOKEN_EXPIRE_MINUTES <= 0 or self.JWT_ACCESS_TOKEN_EXPIRE_MINUTES > 1440:
                raise ValueError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be between 1 and 1440 minutes outside development")

            # 3. Razorpay test mode & demo enrollment shortcuts forbidden
            if self.RAZORPAY_TEST_MODE:
                raise ValueError("RAZORPAY_TEST_MODE is only allowed when APP_ENV=development")
            if self.PAYMENT_DEMO_MODE:
                raise ValueError("PAYMENT_DEMO_MODE is only allowed when APP_ENV=development")

            # 4. Dev token shortcut forbidden
            if self.ALLOW_DEV_TOKEN:
                raise ValueError("ALLOW_DEV_TOKEN is only allowed when APP_ENV=development")

            # 5. CORS origins must be explicit, non-empty, non-wildcard, and not local/LAN IPs
            if not self.CORS_ORIGINS:
                raise ValueError("CORS_ORIGINS must be configured with explicit origins outside development")
            if any(o.strip() == "*" for o in self.CORS_ORIGINS):
                raise ValueError("Wildcard CORS origins ('*') are not allowed outside development")
            if any("192.168." in o or "localhost" in o or "127.0.0.1" in o for o in self.CORS_ORIGINS):
                raise ValueError("Local and LAN origins are not allowed in CORS_ORIGINS outside development")
        else:
            # In development, ensure FRONTEND_URL is included in CORS_ORIGINS if set
            if self.FRONTEND_URL and self.FRONTEND_URL not in self.CORS_ORIGINS:
                self.CORS_ORIGINS.append(self.FRONTEND_URL)

        return self

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Cached settings singleton to avoid re-reading .env on every request."""
    return Settings()
