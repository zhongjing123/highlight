from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TaskStatus, VideoTask

router = APIRouter(prefix="/tasks", tags=["results"])


@router.get("/{task_id}/download")
def download_result(task_id: str, db: Session = Depends(get_db)):
    task = db.query(VideoTask).filter(VideoTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status != TaskStatus.SUCCESS.value or not task.result_path:
        raise HTTPException(status_code=400, detail="结果视频尚未生成")
    path = Path(task.result_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="结果文件不存在")
    return FileResponse(path, media_type="video/mp4", filename=f"{task_id}_highlight.mp4")
