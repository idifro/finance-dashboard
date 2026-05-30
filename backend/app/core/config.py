from pydantic_settings import BaseSettings, SettingsConfigDict
from pathlib import Path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Database
    database_url: str = "postgresql+psycopg://pfd:pfd_secret@localhost:5432/personal_finance"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Security
    secret_key: str = "changeme_replace_in_production"

    # JWT
    jwt_secret_key: str = "changeme_jwt_secret_replace_in_production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7  # 7 days

    # File storage
    data_dir: Path = Path("./data")

    # Azure OpenAI (primary — uses cognitiveservices / Foundry endpoint)
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""          # e.g. https://resource.cognitiveservices.azure.com/openai/v1/
    azure_openai_api_version: str = "2024-12-01-preview"
    azure_openai_annotation_model: str = "gpt-4o-mini"
    azure_openai_chat_model: str = "gpt-4o"
    # Standard OpenAI fallback (used when azure_openai_endpoint is not set)
    openai_api_key: str = ""
    openai_annotation_model: str = "gpt-4o-mini"
    openai_chat_model: str = "gpt-4o"

    # Langfuse
    langfuse_secret_key: str = ""
    langfuse_public_key: str = ""
    langfuse_host: str = "http://localhost:3000"

    @property
    def raw_files_dir(self) -> Path:
        return self.data_dir / "raw"


settings = Settings()
