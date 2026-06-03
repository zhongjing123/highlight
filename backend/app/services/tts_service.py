import asyncio
import json
import urllib.error
import urllib.request
from pathlib import Path

from app.config import settings
from app.utils.file_utils import ensure_dir


class TTSError(RuntimeError):
    pass


def generate_voice(text: str, output_path: Path) -> Path | None:
    ensure_dir(output_path.parent)
    providers = provider_chain()
    errors: list[str] = []

    for provider in providers:
        try:
            if provider == "aliyun":
                return generate_with_aliyun(text, output_path)
            if provider == "edge":
                return generate_with_edge(text, output_path)
            errors.append(f"{provider}: unsupported provider")
        except Exception as exc:
            output_path.unlink(missing_ok=True)
            errors.append(f"{provider}: {exc}")

    output_path.unlink(missing_ok=True)
    return None


def provider_chain() -> list[str]:
    providers: list[str] = []
    for provider in [settings.tts_provider, settings.tts_fallback_provider]:
        if not provider:
            continue
        normalized = provider.lower().strip()
        if normalized and normalized not in providers:
            providers.append(normalized)
    return providers


def generate_with_aliyun(text: str, output_path: Path) -> Path:
    if not settings.aliyun_tts_appkey or not settings.aliyun_tts_token:
        raise TTSError("缺少 ALIYUN_TTS_APPKEY 或 ALIYUN_TTS_TOKEN")

    payload = {
        "appkey": settings.aliyun_tts_appkey,
        "token": settings.aliyun_tts_token,
        "text": text,
        "format": settings.aliyun_tts_format,
        "sample_rate": settings.aliyun_tts_sample_rate,
        "voice": settings.aliyun_tts_voice,
        "volume": settings.aliyun_tts_volume,
        "speech_rate": settings.aliyun_tts_speech_rate,
        "pitch_rate": settings.aliyun_tts_pitch_rate,
    }
    request = urllib.request.Request(
        settings.aliyun_tts_url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            content_type = response.headers.get("Content-Type", "")
            body = response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise TTSError(f"阿里云 TTS HTTP {exc.code}: {detail}") from exc

    if "audio" not in content_type and settings.aliyun_tts_format not in content_type:
        detail = body.decode("utf-8", errors="replace")
        raise TTSError(f"阿里云 TTS 返回非音频内容: {detail}")
    if not body:
        raise TTSError("阿里云 TTS 返回空音频")

    output_path.write_bytes(body)
    return output_path


def generate_with_edge(text: str, output_path: Path) -> Path:
    try:
        import edge_tts
    except ImportError as exc:
        raise TTSError("未安装 edge-tts") from exc

    async def _run() -> None:
        communicate = edge_tts.Communicate(
            text,
            settings.tts_voice,
            rate=settings.tts_rate,
            volume=settings.tts_volume,
        )
        await communicate.save(str(output_path))

    asyncio.run(_run())
    if not output_path.exists() or output_path.stat().st_size == 0:
        raise TTSError("Edge-TTS 返回空音频")
    return output_path
