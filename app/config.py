from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings kept in one place for easy production hardening."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    user_id: str = "demo_user"
    ollama_base_url: str = "http://ollama:11434"
    chat_model: str = "llama3.2:3b"
    embedding_model: str = "nomic-embed-text"

    data_dir: Path = Path("/app/data")
    chroma_dir: Path = Path("/app/chroma_db")
    chroma_collection: str = "local_documents"

    chunk_size: int = 800
    chunk_overlap: int = 120
    retrieval_k: int = 4
    min_relevance_score: float = 0.25
    max_history_messages: int = 8
    max_context_chars: int = 3500
    ollama_keep_alive: str = "10m"
    ollama_num_ctx: int = 4096
    ollama_num_predict: int = 512


settings = Settings()
