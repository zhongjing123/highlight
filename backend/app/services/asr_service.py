from collections.abc import Callable
from pathlib import Path

from app.config import settings


ProgressCallback = Callable[[float], None]


def transcribe_audio(
    audio_path: Path,
    model_name: str = "small",
    duration: float | None = None,
    progress_callback: ProgressCallback | None = None,
) -> list[dict]:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        return []

    model = WhisperModel(
        model_name,
        device=settings.whisper_device,
        compute_type=settings.whisper_compute_type,
    )
    segments, _ = model.transcribe(
        str(audio_path),
        language="zh",
        vad_filter=True,
        beam_size=settings.whisper_beam_size,
    )

    results: list[dict] = []
    last_progress = 0.0
    for segment in segments:
        text = segment.text.strip() if segment.text else ""
        if text:
            results.append(
                {
                    "start": float(segment.start),
                    "end": float(segment.end),
                    "text": text,
                }
            )
        if progress_callback and duration:
            current = min(1.0, max(0.0, float(segment.end) / duration))
            if current - last_progress >= 0.01 or current >= 1.0:
                last_progress = current
                progress_callback(current)
    return results
