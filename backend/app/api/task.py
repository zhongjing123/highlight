from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import HighlightSegment, TaskStatus, VideoTask
from app.schemas.segment_schema import SegmentData
from app.utils.response_utils import ok
from app.workers.highlight_task import process_highlight_task, run_pipeline

router = APIRouter(prefix="/tasks", tags=["tasks"])


def get_task_or_404(db: Session, task_id: str) -> VideoTask:
    task = db.query(VideoTask).filter(VideoTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.post("/{task_id}/start")
def start_task(task_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    task = get_task_or_404(db, task_id)
    if task.status in {
        TaskStatus.PROCESSING.value,
        TaskStatus.EXTRACTING_AUDIO.value,
        TaskStatus.TRANSCRIBING.value,
        TaskStatus.DETECTING.value,
        TaskStatus.ANALYZING.value,
        TaskStatus.CLIPPING.value,
        TaskStatus.COMMENTARY.value,
        TaskStatus.GENERATING_SCRIPT.value,
        TaskStatus.TTS.value,
        TaskStatus.GENERATING_VOICE.value,
        TaskStatus.COMPOSING.value,
        TaskStatus.SUCCESS.value,
    }:
        return ok({"taskId": task_id, "status": task.status}, "任务无需重复启动")

    task.status = TaskStatus.PROCESSING.value
    task.progress = max(task.progress, 1)
    task.error_msg = None
    db.add(task)
    db.commit()

    if broker_available():
        process_highlight_task.delay(task_id)
    else:
        background_tasks.add_task(run_pipeline, task_id)

    return ok({"taskId": task_id, "status": TaskStatus.PROCESSING.value}, "任务已启动")


@router.get("/{task_id}")
def get_task(task_id: str, db: Session = Depends(get_db)):
    task = get_task_or_404(db, task_id)
    return ok(task_payload(task, "tasks"))


@router.get("/{task_id}/segments")
def get_segments(task_id: str, db: Session = Depends(get_db)):
    get_task_or_404(db, task_id)
    rows = (
        db.query(HighlightSegment)
        .filter(HighlightSegment.task_id == task_id)
        .order_by(HighlightSegment.start_time.asc())
        .all()
    )
    return ok([segment_payload(row) for row in rows])


def task_payload(task: VideoTask, route_group: str = "tasks") -> dict:
    result_url = (
        f"/api/{route_group}/{task.task_id}/download"
        if task.result_path and task.status == TaskStatus.SUCCESS.value
        else None
    )
    return {
        "taskId": task.task_id,
        "filename": task.filename,
        "videoName": task.filename,
        "status": task.status,
        "progress": task.progress,
        "duration": task.duration,
        "width": task.width,
        "height": task.height,
        "fps": task.fps,
        "codec": task.codec,
        "resultUrl": result_url,
        "outputPath": task.result_path,
        "errorMsg": task.error_msg,
        "errorMessage": task.error_msg,
    }


def segment_payload(row: HighlightSegment) -> dict:
    return SegmentData.model_validate(
        {
            "id": row.id,
            "segmentIndex": row.segment_index,
            "startTime": row.start_time,
            "endTime": row.end_time,
            "eventTime": row.event_time,
            "eventType": row.event_type,
            "score": row.score,
            "confidence": row.confidence or row.score,
            "reason": row.reason,
            "asrText": row.asr_text,
            "subtitleText": row.subtitle_text or row.asr_text,
            "narrationText": row.narration_text,
        }
    ).model_dump(by_alias=True)


def broker_available() -> bool:
    try:
        import redis

        client = redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=1)
        return bool(client.ping())
    except Exception:
        return False
