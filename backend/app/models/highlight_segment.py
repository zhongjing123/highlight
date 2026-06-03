from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class HighlightSegment(Base):
    __tablename__ = "highlight_segment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    segment_index: Mapped[int] = mapped_column(Integer, nullable=True)
    start_time: Mapped[float] = mapped_column(Float, nullable=False)
    end_time: Mapped[float] = mapped_column(Float, nullable=False)
    event_time: Mapped[float] = mapped_column(Float, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), default="goal_candidate", nullable=True)
    score: Mapped[float] = mapped_column(Float, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=True)
    asr_text: Mapped[str] = mapped_column(Text, nullable=True)
    subtitle_text: Mapped[str] = mapped_column(Text, nullable=True)
    narration_text: Mapped[str] = mapped_column(Text, nullable=True)
    clip_path: Mapped[str] = mapped_column(Text, nullable=True)
    voice_path: Mapped[str] = mapped_column(Text, nullable=True)
    subtitle_path: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
