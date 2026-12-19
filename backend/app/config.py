from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./career_analyzer.db"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    jwt_secret: str = "dev-only-change-me"
    access_token_minutes: int = 60
    cors_origins: str = "http://localhost:5173"
    cors_origin_regex: str = r"https://.*\.vercel\.app"
    max_upload_mb: int = 5

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
