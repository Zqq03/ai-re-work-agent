from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    ENV: str = "dev"
    SECRET_KEY: str = "default-secret-key-change-me-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    DATABASE_URL: str = "sqlite+aiosqlite:///./dev.db"
    FRONTEND_CORS_ORIGIN: str = "http://localhost:5173"
    LLM_MOCK_ENABLED: bool = True

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
