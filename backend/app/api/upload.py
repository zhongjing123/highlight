from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import HighlightSegment, TaskStatus, VideoTask
from app.api.task import broker_available, get_task_or_404, segment_payload, task_payload
from app.utils.file_utils import ensure_dir, new_task_id, safe_suffix
from app.utils.response_utils import ok
from app.workers.highlight_task import process_highlight_task, run_pipeline

router = APIRouter(prefix="/videos", tags=["videos"])


class LocalVideoRequest(BaseModel):
    video_path: str = Field(alias="videoPath")

    model_config = {"populate_by_name": True}


@router.post("/upload")
async def upload_video(file: UploadFile = File(...), db: Session = Depends(get_db)):
    suffix = safe_suffix(file.filename or "")
    if suffix not in settings.allowed_video_extensions:
        raise HTTPException(status_code=400, detail="文件格式不支持，仅支持 mp4、mov、mkv、webm")

    task_id = new_task_id()
    upload_dir = ensure_dir(settings.upload_dir / task_id)
    original_path = upload_dir / f"original{suffix}"

    size = 0
    max_bytes = settings.max_upload_mb * 1024 * 1024
    with original_path.open("wb") as output:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > max_bytes:
                original_path.unlink(missing_ok=True)
                raise HTTPException(status_code=400, detail="文件过大")
            output.write(chunk)

    if size == 0:
        original_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="文件为空")

    task = VideoTask(
        task_id=task_id,
        filename=Path(file.filename or original_path.name).name,
        original_path=str(original_path),
        status=TaskStatus.UPLOADED.value,
        progress=0,
    )
    db.add(task)
    db.commit()
    return ok({"taskId": task_id, "videoName": task.filename, "status": task.status}, "上传成功")


@router.post("/from-path")
def create_video_from_path(payload: LocalVideoRequest, db: Session = Depends(get_db)):
    video_path = Path(payload.video_path).expanduser()
    if not video_path.exists() or not video_path.is_file():
        raise HTTPException(status_code=400, detail="本地视频文件不存在")

    suffix = safe_suffix(video_path.name)
    if suffix not in settings.allowed_video_extensions:
        raise HTTPException(status_code=400, detail="文件格式不支持，仅支持 mp4、mov、mkv、webm")

    task_id = new_task_id()
    task = VideoTask(
        task_id=task_id,
        filename=video_path.name,
        original_path=str(video_path.resolve()),
        status=TaskStatus.UPLOADED.value,
        progress=0,
    )
    db.add(task)
    db.commit()
    return ok(
        {
            "taskId": task_id,
            "videoName": task.filename,
            "videoPath": task.original_path,
            "status": task.status,
        },
        "本地视频任务创建成功",
    )


@router.post("/{task_id}/process")
def process_video(task_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    task = get_task_or_404(db, task_id)
    if task.status == TaskStatus.SUCCESS.value:
        return ok({"taskId": task_id, "status": task.status}, "任务已完成")
    if task.status != TaskStatus.FAILED.value and task.progress > 0 and task.status != TaskStatus.UPLOADED.value:
        return ok({"taskId": task_id, "status": task.status}, "任务已在处理中")

    task.status = TaskStatus.PROCESSING.value
    task.progress = 1
    task.error_msg = None
    db.add(task)
    db.commit()
    if broker_available():
        process_highlight_task.delay(task_id)
    else:
        background_tasks.add_task(run_pipeline, task_id)
    return ok({"taskId": task_id, "status": TaskStatus.PROCESSING.value}, "任务已提交")


@router.post("/{task_id}/retry")
def retry_video(task_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    task = get_task_or_404(db, task_id)
    if task.status != TaskStatus.FAILED.value:
        return ok({"taskId": task_id, "status": task.status}, "只有失败任务需要重试")
    return process_video(task_id, background_tasks, db)


@router.get("/{task_id}")
def get_video_task(task_id: str, db: Session = Depends(get_db)):
    task = get_task_or_404(db, task_id)
    return ok(task_payload(task, "videos"))


@router.get("/{task_id}/segments")
def get_video_segments(task_id: str, db: Session = Depends(get_db)):
    get_task_or_404(db, task_id)
    rows = (
        db.query(HighlightSegment)
        .filter(HighlightSegment.task_id == task_id)
        .order_by(HighlightSegment.start_time.asc())
        .all()
    )
    return ok([segment_payload(row) for row in rows])


@router.get("/{task_id}/download")
def download_video_result(task_id: str, db: Session = Depends(get_db)):
    task = get_task_or_404(db, task_id)
    if task.status != TaskStatus.SUCCESS.value or not task.result_path:
        raise HTTPException(status_code=400, detail="结果视频尚未生成")
    path = Path(task.result_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="结果文件不存在")
    return FileResponse(path, media_type="video/mp4", filename=f"{task_id}_final_highlight.mp4")
