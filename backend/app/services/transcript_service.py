import json
from pathlib import Path

from app.utils.file_utils import ensure_dir


def save_transcript(segments: list[dict], output_path: Path) -> Path:
    ensure_dir(output_path.parent)
    output_path.write_text(
        json.dumps(segments, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return output_path
