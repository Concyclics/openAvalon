from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "openAvalon"
    database_url: str = f"sqlite:///{BASE_DIR / 'openavalon.db'}"
    frontend_api_base: str = "http://localhost:8010"
    default_room_size: int = 5
    backend_port: int = 8010
    llm_base_url: str = "http://localhost:8000/v1"
    llm_api_style: str = "openai_chat"
    llm_model: str = "default"
    agent_timeout_ms: int = 15000
    agent_max_retries: int = 2
    llm_max_tokens: int = 220
    llm_disable_thinking: bool = True
    experiment_output_dir: str = str(BASE_DIR / "artifacts" / "experiments")

    model_config = SettingsConfigDict(env_prefix="OPENAVALON_", extra="ignore")


settings = Settings()
