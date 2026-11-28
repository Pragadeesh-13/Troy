from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Local Bionic / OpenAI-compatible LLM settings
    llm_base_url: str = "http://localhost:11434/v1"
    llm_model: str = "bionic"
    llm_api_key: str = "not-needed"
    llm_temperature: float = 0.1

    # SQLite database paths
    data_dir: Path = Path("./data")
    crm_db_path: Path = Path("./data/crm_simulator.db")
    memory_db_path: Path = Path("./data/troy_memory.db")
    checkpoint_db_path: Path = Path("./data/troy_checkpoints.db")

    # Execution loop guardrails
    max_iterations: int = 12

    def ensure_data_dir(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.crm_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.memory_db_path.parent.mkdir(parents=True, exist_ok=True)
        self.checkpoint_db_path.parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
