from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "MediGrid AI"
    APP_VERSION: str = "1.0.0"
    DATABASE_URL: str = "sqlite:///./medigrid_local.db"
    JWT_SECRET: str = "medigrid-ai-local-dev-secret-key-2026"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24
    H3_RESOLUTION: int = 7
    DEFAULT_EXPIRY_WINDOW_DAYS: int = 30
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
