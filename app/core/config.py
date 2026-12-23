from secrets import token_urlsafe
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "DocuMind AI API"
    VERSION: str = "0.2.0"
    API_V1_STR: str = "/api/v1"

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_USE_VERTEXAI: bool = False

    DATABASE_URL: str = "sqlite+aiosqlite:///./documind.db"
    MAX_FILE_SIZE_MB: int = 30

    # RAG Settings
    ENABLE_RAG: bool = True
    EMBEDDING_MODEL: str = "gemini-embedding-001"  # Gemini embedding model
    VECTOR_DIMENSIONS: int = 768  # gemini-embedding-001 = 768 dimensions
    CHUNK_SIZE: int = 1000
    CHUNK_OVERLAP: int = 200
    TOP_K_RESULTS: int = 5
    SIMILARITY_THRESHOLD: float = 0.7

    # Auth Settings
    SECRET_KEY: str = Field(default_factory=lambda: token_urlsafe(48), min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    REDIS_URL: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_retrieval(self):
        if self.VECTOR_DIMENSIONS != 768:
            raise ValueError("Database schema requires 768 dimensions")
        if not 0 <= self.CHUNK_OVERLAP < self.CHUNK_SIZE:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        if min(self.TOP_K_RESULTS, self.RATE_LIMIT_REQUESTS, self.RATE_LIMIT_WINDOW_SECONDS) < 1:
            raise ValueError("Search and rate limits must be positive")
        return self

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024


settings = Settings()
