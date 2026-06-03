from pathlib import Path
from uuid import uuid4


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_suffix(filename: str) -> str:
    return Path(filename).suffix.lower()


def new_task_id() -> str:
    from datetime import datetime

    return f"{datetime.now():%Y%m%d_%H%M%S}_{uuid4().hex[:8]}"
