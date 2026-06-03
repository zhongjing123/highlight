from pathlib import Path

from app.utils.ffmpeg_utils import ffprobe_duration, ffprobe_video_info, run_ffmpeg
from app.utils.file_utils import ensure_dir


def get_video_duration(video_path: Path) -> float:
    return ffprobe_duration(video_path)


def get_video_info(video_path: Path) -> dict:
    return ffprobe_video_info(video_path)


def clip_video(video_path: Path, output_path: Path, start: float, end: float) -> Path:
    ensure_dir(output_path.parent)
    duration = max(0.1, end - start)
    run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-ss",
            f"{start:.3f}",
            "-i",
            str(video_path),
            "-t",
            f"{duration:.3f}",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    )
    return output_path


def concat_videos(video_paths: list[Path], output_path: Path) -> Path:
    ensure_dir(output_path.parent)
    list_file = output_path.parent / "concat.txt"
    lines = [f"file '{path.resolve().as_posix()}'" for path in video_paths]
    list_file.write_text("\n".join(lines), encoding="utf-8")
    run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    )
    return output_path
