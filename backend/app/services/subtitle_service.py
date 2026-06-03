from pathlib import Path

from app.utils.file_utils import ensure_dir
from app.utils.time_utils import seconds_to_srt_time


def generate_srt(text: str, output_path: Path, duration: float) -> Path:
    ensure_dir(output_path.parent)
    end = max(2.0, min(duration, max(6.0, len(text) / 5)))
    output_path.write_text(
        f"1\n{seconds_to_srt_time(0)} --> {seconds_to_srt_time(end)}\n{text}\n",
        encoding="utf-8",
    )
    return output_path
