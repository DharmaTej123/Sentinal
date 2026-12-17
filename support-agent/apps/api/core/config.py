from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../../.env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://support:support@localhost:5432/support_agent"
    JWT_SECRET_KEY: str = "dev-secret-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ANTHROPIC_API_KEY: str | None = None
    VOYAGE_API_KEY: str | None = None
    ENVIRONMENT: str = "local"
    CORS_ORIGINS: str = "http://localhost:3000"


settings = Settings()
