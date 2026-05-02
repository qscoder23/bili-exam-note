from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # LLM
    llm_base_url: str = Field(default="https://api.example.com/v1", alias="LLM_BASE_URL")
    llm_api_key: str = Field(default="replace_me", alias="LLM_API_KEY")
    llm_model: str = Field(default="replace_me", alias="LLM_MODEL")
    llm_timeout_seconds: int = Field(default=120, alias="LLM_TIMEOUT_SECONDS")
    llm_max_retries: int = Field(default=3, alias="LLM_MAX_RETRIES")
    llm_price_per_1k_tokens: float = Field(
        default=0.0, alias="LLM_PRICE_PER_1K_TOKENS"
    )

    # Bilibili
    bilibili_cookie: str = Field(default="", alias="BILIBILI_COOKIE")
    bilibili_user_agent: str = Field(default="", alias="BILIBILI_USER_AGENT")
    bilibili_request_interval_seconds: float = Field(default=1.5, alias="BILIBILI_REQUEST_INTERVAL_SECONDS")
    bilibili_max_retries: int = Field(default=3, alias="BILIBILI_MAX_RETRIES")
    bilibili_wbi_cache_ttl: int = Field(default=3600, alias="BILIBILI_WBI_CACHE_TTL")

    # Batch
    batch_max_retries: int = Field(default=3, alias="BATCH_MAX_RETRIES")
    batch_concurrency: int = Field(default=3, alias="BATCH_CONCURRENCY")
    batch_rate_limit: float = Field(default=10.0, alias="BATCH_RATE_LIMIT")

    # ASR
    asr_enabled: bool = Field(default=True, alias="ASR_ENABLED")
    # ASR provider: "local" (faster-whisper), "openai" (OpenAI-compatible HTTP), "volc" (火山引擎 WebSocket)
    asr_provider: str = Field(default="local", alias="ASR_PROVIDER")
    # Local ASR settings
    asr_model: str = Field(default="small", alias="ASR_MODEL")
    asr_device: str = Field(default="auto", alias="ASR_DEVICE")
    asr_compute_type: str = Field(default="auto", alias="ASR_COMPUTE_TYPE")
    # OpenAI-compatible ASR settings
    asr_api_base_url: str = Field(default="", alias="ASR_API_BASE_URL")
    asr_api_key: str = Field(default="", alias="ASR_API_KEY")
    # 火山引擎 ASR settings
    asr_volc_api_key: str = Field(default="", alias="ASR_VOLC_API_KEY")
    asr_volc_resource_id: str = Field(default="volc.seedasr.sauc.duration", alias="ASR_VOLC_RESOURCE_ID")

    # Output
    default_vault_path: str = Field(default="", alias="DEFAULT_VAULT_PATH")
    default_output_dir: str = Field(default="./vault_output", alias="DEFAULT_OUTPUT_DIR")

    # Cache
    cache_dir: str = Field(default="./data/cache", alias="CACHE_DIR")
    database_url: str = Field(default="sqlite:///./data/db/app.sqlite3", alias="DATABASE_URL")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "populate_by_name": True}


settings = Settings()
