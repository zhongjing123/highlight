from pydantic import BaseModel, Field


class SegmentData(BaseModel):
    id: int
    segment_index: int | None = Field(default=None, alias="segmentIndex")
    start_time: float = Field(alias="startTime")
    end_time: float = Field(alias="endTime")
    event_time: float = Field(alias="eventTime")
    event_type: str | None = Field(alias="eventType")
    score: float | None
    confidence: float | None
    reason: str | None
    asr_text: str | None = Field(alias="asrText")
    subtitle_text: str | None = Field(default=None, alias="subtitleText")
    narration_text: str | None = Field(alias="narrationText")

    model_config = {"populate_by_name": True}
