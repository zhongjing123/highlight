from pathlib import Path

from app.services.audio_service import has_audio_stream
from app.services.video_service import concat_videos
from app.utils.ffmpeg_utils import run_ffmpeg
from app.utils.file_utils import ensure_dir


def compose_segment(clip_path: Path, voice_path: Path | None, subtitle_path: Path | None, output_path: Path) -> Path:
    ensure_dir(output_path.parent)
    clip_has_audio = has_audio_stream(clip_path)
    voice_has_audio = bool(voice_path and voice_path.exists() and voice_path.stat().st_size > 0)

    if voice_has_audio and clip_has_audio:
        filter_complex = "[0:a]volume=0.3[a0];[1:a]volume=1.0[a1];[a0][a1]amix=inputs=2:duration=first:dropout_transition=2[a]"
        args = [
            "ffmpeg",
            "-y",
            "-i",
            str(clip_path),
            "-i",
            str(voice_path),
            "-filter_complex",
            filter_complex,
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-shortest",
        ]
    elif voice_has_audio:
        args = [
            "ffmpeg",
            "-y",
            "-i",
            str(clip_path),
            "-i",
            str(voice_path),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            "-shortest",
        ]
    elif clip_has_audio:
        args = ["ffmpeg", "-y", "-i", str(clip_path), "-c:v", "libx264", "-c:a", "aac"]
    else:
        args = ["ffmpeg", "-y", "-i", str(clip_path), "-c:v", "libx264", "-an"]

    if subtitle_path and subtitle_path.exists():
        escaped = str(subtitle_path.resolve()).replace("\\", "/").replace(":", "\\:")
        args.extend(["-vf", f"subtitles='{escaped}'"])

    args.extend(["-movflags", "+faststart", str(output_path)])
    run_ffmpeg(args)
    return output_path


def compose_final(segment_outputs: list[Path], output_path: Path) -> Path:
    if not segment_outputs:
        raise ValueError("没有可合成的视频片段")
    if len(segment_outputs) == 1:
        ensure_dir(output_path.parent)
        run_ffmpeg(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(segment_outputs[0]),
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
    return concat_videos(segment_outputs, output_path)
