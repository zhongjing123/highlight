from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "Football Highlight AI"
    api_prefix: str = "/api"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    storage_root: Path = Path("storage")
    upload_dir: Path = Path("storage/uploads")
    audio_dir: Path = Path("storage/audio")
    clip_dir: Path = Path("storage/clips")
    voice_dir: Path = Path("storage/voices")
    subtitle_dir: Path = Path("storage/subtitles")
    output_dir: Path = Path("storage/outputs")

    redis_url: str = "redis://localhost:6379/0"
    database_url: str = "mysql+pymysql://root:123456@127.0.0.1:3306/highlight?charset=utf8mb4"

    default_pre_seconds: int = 20
    default_post_seconds: int = 25
    merge_interval_seconds: int = 15
    highlight_score_threshold: float = 0.75
    candidate_score_threshold: float = 0.55

    tts_provider: str = "aliyun"
    tts_fallback_provider: str | None = "edge"
    tts_voice: str = "zh-CN-YunxiNeural"
    tts_rate: str = "+15%"
    tts_volume: str = "+0%"
    aliyun_tts_url: str = "https://nls-gateway-cn-shanghai.aliyuncs.com/stream/v1/tts"
    aliyun_tts_appkey: str | None = None
    aliyun_tts_token: str | None = None
    aliyun_tts_voice: str = "xiaoyun"
    aliyun_tts_format: str = "mp3"
    aliyun_tts_sample_rate: int = 16000
    aliyun_tts_volume: int = 50
    aliyun_tts_speech_rate: int = 0
    aliyun_tts_pitch_rate: int = 0
    output_resolution: str = "1920x1080"
    output_fps: int = 30
    max_upload_mb: int = 2048
    allowed_video_extensions: set[str] = {".mp4", ".mov", ".mkv", ".webm"}

    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_beam_size: int = 1
    llm_provider: str = "local"
    openai_api_key: str | None = None
    openai_base_url: str | None = None
    openai_model: str = "gpt-4o-mini"

    celery_task_always_eager: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
