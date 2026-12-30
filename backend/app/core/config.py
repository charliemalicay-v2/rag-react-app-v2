import os
from functools import lru_cache
from typing import List, Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
 
    openai_api_key: Optional[str] = None
    anthropic_api_key: Optional[str] = None
    nvidia_api_key: Optional[str] = None
    hf_token: Optional[str] = None

    chroma_api_key: Optional[str] = None
    chroma_tenant: str = "default"
    chroma_database: str = "default"
    chroma_host: str = "localhost"
    chroma_port: int = 8001
    chroma_ssl: bool = False
    chroma_collection_name: str = "smartmove-collection"

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: Optional[str] = None
    backend_cors_origins: List[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://localhost:8000"])
    agent_model_name: str = "minimax-m3:cloud"
    embeddings_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"

    @model_validator(mode="after")
    def validate_openai_key(self):
        if self.agent_model_name and any(x in self.agent_model_name for x in ("gpt", "o1", "o3")):
            if not self.openai_api_key:
                raise ValueError(
                    f"Model '{self.agent_model_name}' requires OPENAI_API_KEY to be set in .env"
                )
        return self

    @model_validator(mode="after")
    def validate_nvidia_key(self):
        if self.agent_model_name and "/" in self.agent_model_name:
            if not self.nvidia_api_key:
                raise ValueError(
                    f"Model '{self.agent_model_name}' requires NVIDIA_API_KEY to be set in .env"
                )
        return self


@lru_cache()
def get_settings() -> Settings:
    return Settings()
