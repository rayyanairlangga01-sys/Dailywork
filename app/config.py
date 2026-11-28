from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path

class Settings(BaseSettings):
    app_name: str = "Daily work"
    environment: str = "development"
    timezone: str = "Asia/Jakarta"
    secret_key: str = "unsafe-dev-key-change-me"
    database_url: str = "sqlite:///./dailywork.db"
    admin_email: str = ""
    admin_name: str = "Cipungganteng"
    owner_email: str = ""
    session_cookie_secure: bool = False
    trusted_origins: str = ""
    ai_base_url: str = ""
    ai_api_key: str = ""
    ai_model: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_starttls: bool = True
    public_app_url: str = "http://localhost:8000"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/auth/google/callback"
    upload_dir: str = "./uploads"
    enable_code_runner: bool = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
