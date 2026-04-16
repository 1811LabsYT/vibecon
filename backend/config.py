from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_WEBHOOK_SECRET: str = ""
    SUPABASE_URL: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""
    GEMINI_IMAGE_MODEL: str = "gemini-3.1-flash"
    GEMINI_VISION_MODEL: str = "gemini-3.1-flash"
    GEMINI_ASR_MODEL: str = "gemini-3.1-flash"
    SARVAM_API_KEY: str = ""
    WEBHOOK_URL: str = ""
    APP_ADMIN_SECRET: str = ""
    MONGO_URL: str = ""
    DB_NAME: str = ""
    CORS_ORIGINS: str = "*"


settings = Settings()
