import json
import subprocess
from pathlib import Path


class FFmpegError(RuntimeError):
    pass


def run_ffmpeg(args: list[str]) -> None:
    process = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if process.returncode != 0:
        detail = (process.stderr or "").strip() or (process.stdout or "").strip()
        raise FFmpegError(detail)


def ffprobe_duration(path: Path) -> float:
    args = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(path),
    ]
    process = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if process.returncode != 0:
        raise FFmpegError((process.stderr or "").strip() or "ffprobe failed")
    payload = json.loads(process.stdout)
    return float(payload["format"]["duration"])


def ffprobe_video_info(path: Path) -> dict:
    args = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-show_streams",
        "-of",
        "json",
        str(path),
    ]
    process = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if process.returncode != 0:
        raise FFmpegError((process.stderr or "").strip() or "ffprobe failed")
    payload = json.loads(process.stdout)
    video_stream = next((stream for stream in payload.get("streams", []) if stream.get("codec_type") == "video"), {})
    return {
        "duration": float(payload.get("format", {}).get("duration") or 0),
        "width": int(video_stream.get("width") or 0) or None,
        "height": int(video_stream.get("height") or 0) or None,
        "fps": parse_fps(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")),
        "codec": video_stream.get("codec_name"),
    }


def parse_fps(value: str | None) -> float | None:
    if not value or value == "0/0":
        return None
    if "/" not in value:
        try:
            return float(value)
        except ValueError:
            return None
    numerator, denominator = value.split("/", 1)
    try:
        den = float(denominator)
        return float(numerator) / den if den else None
    except ValueError:
        return None
