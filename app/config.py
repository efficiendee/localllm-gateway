"""Application configuration via environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Gateway configuration loaded from environment / .env file."""

    ollama_base_url: str = "http://ollama:11434"
    gateway_host: str = "0.0.0.0"
    gateway_port: int = 8000
    database_path: str = "/app/data/gateway.db"
    rate_limit_rpm: int = 60
    cors_origins: str = "*"
    max_request_size: int = 1_048_576
    log_retention_days: int = 30

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
