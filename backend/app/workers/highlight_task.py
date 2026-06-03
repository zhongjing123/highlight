from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal, init_db
from app.models import Commentary, HighlightSegment, TaskStatus, VideoTask
from app.services import asr_service, audio_service, compose_service, highlight_detect_service
from app.services import llm_service, subtitle_service, transcript_service, tts_service, video_service
from app.workers.celery_app import celery_app


def update_task(db: Session, task: VideoTask, status: TaskStatus, progress: int, error_msg: str | None = None) -> None:
    task.status = status.value
    task.progress = progress
    task.error_msg = error_msg
    db.add(task)
    db.commit()
    db.refresh(task)


@celery_app.task(name="app.workers.highlight_task.process_highlight_task", bind=True, max_retries=1)
def process_highlight_task(self, task_id: str) -> None:
    run_pipeline(task_id)


def run_pipeline(task_id: str) -> None:
    init_db()
    db = SessionLocal()
    task = db.query(VideoTask).filter(VideoTask.task_id == task_id).first()
    if not task:
        db.close()
        return

    try:
        update_task(db, task, TaskStatus.PROCESSING, 5)
        original_path = Path(task.original_path)

        video_info = video_service.get_video_info(original_path)
        task.duration = video_info.get("duration")
        task.width = video_info.get("width")
        task.height = video_info.get("height")
        task.fps = video_info.get("fps")
        task.codec = video_info.get("codec")
        db.add(task)
        db.commit()

        duration = float(task.duration or video_service.get_video_duration(original_path))
        sidecar_audio_path = audio_service.find_sidecar_audio(original_path)
        has_audio = audio_service.has_audio_stream(original_path) or bool(sidecar_audio_path)
        audio_path = settings.audio_dir / task_id / "audio.wav"
        asr_segments: list[dict] = []
        peaks: list[dict] = []

        if has_audio:
            update_task(db, task, TaskStatus.EXTRACTING_AUDIO, 15)
            audio_source = sidecar_audio_path or original_path
            audio_service.extract_audio(audio_source, audio_path)
            task.audio_path = str(audio_path)
            db.commit()

            update_task(db, task, TaskStatus.TRANSCRIBING, 30)

            def update_transcribe_progress(ratio: float) -> None:
                progress = 30 + int(ratio * 14)
                if progress > task.progress:
                    update_task(db, task, TaskStatus.TRANSCRIBING, min(progress, 44))

            asr_segments = asr_service.transcribe_audio(
                audio_path,
                settings.whisper_model,
                duration=duration,
                progress_callback=update_transcribe_progress,
            )
            peaks = audio_service.analyze_volume_peaks(audio_path)
        else:
            task.audio_path = None
            task.error_msg = "输入视频没有音频流，已跳过 ASR 和音量分析，使用 fallback 片段"
            db.add(task)
            db.commit()

        transcript_service.save_transcript(
            asr_segments,
            settings.subtitle_dir / task_id / "transcript.json",
        )

        update_task(db, task, TaskStatus.DETECTING, 45)
        detected_segments = highlight_detect_service.detect_highlights(asr_segments, peaks, duration)
        if not detected_segments:
            raise RuntimeError("未识别到精彩片段")

        db.query(HighlightSegment).filter(HighlightSegment.task_id == task_id).delete()
        db.query(Commentary).filter(Commentary.task_id == task_id).delete()
        db.commit()

        update_task(db, task, TaskStatus.CLIPPING, 60)
        composed_segments: list[Path] = []
        total = len(detected_segments)
        for index, segment_data in enumerate(detected_segments, start=1):
            clip_path = settings.clip_dir / task_id / f"clip_{index:03}.mp4"
            video_service.clip_video(
                original_path,
                clip_path,
                float(segment_data["start_time"]),
                float(segment_data["end_time"]),
            )

            update_task(db, task, TaskStatus.COMMENTARY, 65 + int(index / total * 10))
            narration = llm_service.generate_narration(segment_data)

            update_task(db, task, TaskStatus.TTS, 75 + int(index / total * 5))
            voice_path = settings.voice_dir / task_id / f"voice_{index:03}.mp3"
            generated_voice = tts_service.generate_voice(narration, voice_path)
            if generated_voice is None:
                task.error_msg = "TTS 生成失败，已临时跳过配音并继续合成视频"
                db.add(task)
                db.commit()

            subtitle_path = settings.subtitle_dir / task_id / f"subtitle_{index:03}.srt"
            subtitle_service.generate_srt(narration, subtitle_path, float(segment_data["end_time"]) - float(segment_data["start_time"]))

            composed_path = settings.clip_dir / task_id / f"composed_{index:03}.mp4"
            compose_service.compose_segment(clip_path, generated_voice, subtitle_path, composed_path)
            composed_segments.append(composed_path)

            segment = HighlightSegment(
                    task_id=task_id,
                    segment_index=index,
                    start_time=float(segment_data["start_time"]),
                    end_time=float(segment_data["end_time"]),
                    event_time=float(segment_data["event_time"]),
                    event_type=segment_data.get("event_type", "goal_candidate"),
                    score=float(segment_data["score"]),
                    confidence=float(segment_data.get("confidence") or segment_data["score"]),
                    reason=segment_data.get("reason"),
                    asr_text=segment_data.get("asr_text"),
                    subtitle_text=segment_data.get("subtitle_text"),
                    narration_text=narration,
                    clip_path=str(clip_path),
                    voice_path=str(generated_voice) if generated_voice else None,
                    subtitle_path=str(subtitle_path),
                )
            db.add(segment)
            db.flush()
            db.add(
                Commentary(
                    task_id=task_id,
                    segment_id=segment.id,
                    commentary_text=narration,
                    audio_path=str(generated_voice) if generated_voice else None,
                )
            )
            db.commit()

        update_task(db, task, TaskStatus.COMPOSING, 90)
        final_path = settings.output_dir / task_id / "final.mp4"
        compose_service.compose_final(composed_segments, final_path)
        task.result_path = str(final_path)
        update_task(db, task, TaskStatus.SUCCESS, 100)
    except Exception as exc:
        update_task(db, task, TaskStatus.FAILED, task.progress, str(exc))
        raise
    finally:
        db.close()
