from pathlib import Path
from typing import Literal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Local Unsloth Studio / OpenAI-compatible LLM settings
    llm_provider: Literal["openai", "vertex"] = "openai"
    llm_base_url: str = "http://host.docker.internal:1234/v1"
    llm_model: str = "gemma-4-E4B-it-GGUF"
    llm_api_key: str = "not-needed"
    llm_temperature: float = 0.1

    # Jev-style decision model for fast multi-label category routing
    enable_classifier: bool = True
    classifier_model: str = "Jev-Style-Qwen3.5-2B-Decision-GGUF"
    classifier_base_url: str = "http://host.docker.internal:1234/v1"

    enable_demo_login: bool = True
    database_url: str = ""

    # SQLite database paths
    data_dir: Path = Path("./data")
    crm_db_path: Path = Path("./data/crm_simulator.db")
    memory_db_path: Path = Path("./data/troy_memory.db")
    checkpoint_db_path: Path = Path("./data/troy_checkpoints.db")

    # Execution loop guardrails & CORS
    max_iterations: int = 12
    allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    lock_server_model_config: bool = False

    # Event-driven follow-up & inactivity timers (seconds)
    enable_followup_watcher: bool = True
    followup_checkin_seconds: int = 30
    followup_escalate_seconds: int = 30

    def ensure_data_dir(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.crm_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.memory_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.checkpoint_db_path.parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
