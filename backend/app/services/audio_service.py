import json
import subprocess
from pathlib import Path

from app.utils.ffmpeg_utils import run_ffmpeg
from app.utils.file_utils import ensure_dir


AUDIO_SUFFIXES = {".m4a", ".aac", ".mp3", ".wav", ".flac", ".ogg", ".opus"}


def has_audio_stream(video_path: Path) -> bool:
    args = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a",
        "-show_entries",
        "stream=index",
        "-of",
        "json",
        str(video_path),
    ]
    process = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if process.returncode != 0:
        return False
    try:
        payload = json.loads(process.stdout or "{}")
    except json.JSONDecodeError:
        return False
    return bool(payload.get("streams"))


def find_sidecar_audio(video_path: Path) -> Path | None:
    directory = video_path.parent
    video_stem = normalize_stem(video_path.stem)
    candidates = [path for path in directory.iterdir() if path.is_file() and path.suffix.lower() in AUDIO_SUFFIXES]
    if not candidates:
        return None

    exact = [path for path in candidates if normalize_stem(path.stem) == video_stem]
    if exact:
        return exact[0]

    partial = [
        path
        for path in candidates
        if normalize_stem(path.stem) in video_stem or video_stem in normalize_stem(path.stem)
    ]
    if partial:
        return sorted(partial, key=lambda path: len(path.stem), reverse=True)[0]
    return None


def normalize_stem(value: str) -> str:
    return "".join(char.lower() for char in value if char.isalnum())


def extract_audio(video_path: Path, audio_path: Path) -> Path:
    ensure_dir(audio_path.parent)
    run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-acodec",
            "pcm_s16le",
            "-ar",
            "16000",
            "-ac",
            "1",
            str(audio_path),
        ]
    )
    return audio_path


def analyze_volume_peaks(audio_path: Path, window_seconds: float = 1.0) -> list[dict]:
    args = [
        "ffmpeg",
        "-i",
        str(audio_path),
        "-af",
        f"astats=metadata=1:reset={window_seconds},ametadata=print:key=lavfi.astats.Overall.RMS_level",
        "-f",
        "null",
        "-",
    ]
    process = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if process.returncode != 0:
        return []

    levels: list[tuple[float, float]] = []
    current_time = 0.0
    for line in process.stderr.splitlines():
        if "pts_time:" in line:
            try:
                current_time = float(line.split("pts_time:", 1)[1].split()[0])
            except ValueError:
                continue
        if "lavfi.astats.Overall.RMS_level=" in line:
            try:
                level = float(line.rsplit("=", 1)[1])
                levels.append((current_time, level))
            except ValueError:
                continue

    if not levels:
        return []

    # RMS is in dB and usually negative. Convert to a positive loudness proxy.
    loudness = [(time, max(0.0, 100.0 + db)) for time, db in levels]
    global_avg = sum(value for _, value in loudness) / len(loudness)
    peaks: list[dict] = []
    for idx, (time, value) in enumerate(loudness):
        prev = [v for _, v in loudness[max(0, idx - 10) : idx]]
        prev_avg = sum(prev) / len(prev) if prev else global_avg
        if value > prev_avg * 1.8 and value > global_avg * 1.5:
            score = min(1.0, value / max(prev_avg * 2.5, 1.0))
            peaks.append({"time": time, "score": score, "loudness": value})
    return merge_nearby_peaks(peaks)


def merge_nearby_peaks(peaks: list[dict], min_gap: float = 5.0) -> list[dict]:
    merged: list[dict] = []
    for peak in sorted(peaks, key=lambda item: item["time"]):
        if not merged or peak["time"] - merged[-1]["time"] > min_gap:
            merged.append(peak)
        elif peak["score"] > merged[-1]["score"]:
            merged[-1] = peak
    return merged
