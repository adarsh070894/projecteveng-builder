"""Application configuration with environment variable support."""

from __future__ import annotations

from enum import Enum
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings


class LLMProviderType(str, Enum):
    CLAUDE = "claude"
    OPENAI = "openai"
    OLLAMA = "ollama"


class LogLevel(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class Settings(BaseSettings):
    model_config = {"env_prefix": "ETC_", "env_file": ".env", "env_file_encoding": "utf-8"}

    app_name: str = "EVE-NG Topology Compiler"
    debug: bool = False
    log_level: LogLevel = LogLevel.INFO

    # EVE-NG
    eveng_host: str = "192.168.1.1"
    eveng_port: int = 443
    eveng_username: str = "admin"
    eveng_password: SecretStr = SecretStr("eve")
    eveng_verify_ssl: bool = False
    eveng_api_timeout: int = 30

    # CML
    cml_host: str = "192.168.0.105"
    cml_port: int = 443
    cml_username: str = "admin"
    cml_password: SecretStr = SecretStr("")
    cml_verify_ssl: bool = False

    # Platform: eveng or cml
    platform: str = "eveng"

    # LLM
    llm_provider: LLMProviderType = LLMProviderType.OLLAMA
    llm_model: str = "llama3"
    llm_temperature: float = 0.1
    llm_max_tokens: int = 4096

    # Provider keys
    openai_api_key: SecretStr = SecretStr("")
    anthropic_api_key: SecretStr = SecretStr("")
    ollama_base_url: str = "http://localhost:11434"

    # Database
    database_url: str = "postgresql+asyncpg://eveng:eveng@localhost:5432/eveng_compiler"

    # IPAM defaults
    ipam_supernet: str = "10.0.0.0/8"
    ipam_loopback_pool: str = "10.255.0.0/16"
    ipam_p2p_pool: str = "10.0.0.0/16"
    ipam_lan_pool: str = "10.100.0.0/16"

    # Deployment
    deploy_startup_wait: int = 60
    deploy_convergence_wait: int = 30
    deploy_max_retries: int = 3
    deploy_retry_delay: int = 10

    # Paths
    template_dir: Path = Path(__file__).parent / "templates"
    report_dir: Path = Path("reports")

    # FastAPI
    api_host: str = "0.0.0.0"
    api_port: int = 8080
    api_workers: int = 4

    # Security
    api_key: SecretStr = SecretStr("")
    cors_origins: list[str] = ["*"]


def get_settings() -> Settings:
    return Settings()
