from app.config import settings


KEYWORD_RULES: list[tuple[str, str, float]] = [
    ("what a goal", "goal", 1.0),
    ("amazing goal", "goal", 0.95),
    ("goooooal", "goal", 1.0),
    ("goal", "goal", 0.9),
    ("scores", "goal", 0.9),
    ("winner", "winner", 0.9),
    ("last minute", "winner", 0.75),
    ("penalty", "penalty", 0.82),
    ("free kick", "free_kick", 0.78),
    ("what a save", "save", 0.82),
    ("save", "save", 0.72),
    ("red card", "red_card", 0.78),
    ("yellow card", "yellow_card", 0.62),
    ("counter attack", "counter_attack", 0.65),
    ("球进了", "goal", 1.0),
    ("进球", "goal", 0.95),
    ("进了", "goal", 0.95),
    ("破门", "goal", 0.9),
    ("绝杀", "winner", 0.95),
    ("点球", "penalty", 0.82),
    ("任意球", "free_kick", 0.78),
    ("世界波", "goal", 0.82),
    ("扑救", "save", 0.72),
    ("红牌", "red_card", 0.78),
    ("黄牌", "yellow_card", 0.62),
    ("反击", "counter_attack", 0.65),
    ("补时", "winner", 0.6),
    ("射门", "goal_candidate", 0.58),
    ("头球", "goal_candidate", 0.58),
    ("漂亮", "goal_candidate", 0.35),
    ("精彩", "goal_candidate", 0.35),
    ("机会", "goal_candidate", 0.3),
    ("危险", "goal_candidate", 0.32),
    ("禁区", "goal_candidate", 0.28),
    ("门前", "goal_candidate", 0.32),
]


def detect_highlights(asr_segments: list[dict], volume_peaks: list[dict], duration: float) -> list[dict]:
    events: list[dict] = []
    for segment in asr_segments:
        text = segment.get("text", "")
        keyword_score, event_type, matched = score_keywords(text)
        if keyword_score <= 0:
            continue
        event_time = float(segment.get("start") or segment.get("end") or 0)
        peak_score = nearest_peak_score(event_time, volume_peaks)
        total_score = keyword_score * 0.7 + peak_score * 0.3
        if total_score >= settings.candidate_score_threshold:
            events.append(
                {
                    "event_time": event_time,
                    "score": round(total_score, 3),
                    "confidence": round(total_score, 3),
                    "keyword_score": keyword_score,
                    "volume_peak_score": peak_score,
                    "event_type": event_type,
                    "reason": f"检测到关键词：{','.join(matched)}"
                    + ("，并匹配到音量峰值" if peak_score else ""),
                    "asr_text": text,
                    "subtitle_text": text,
                }
            )

    for peak in volume_peaks:
        if any(abs(peak["time"] - event["event_time"]) <= 8 for event in events):
            continue
        score = float(peak.get("score", 0)) * 0.5
        if score >= settings.candidate_score_threshold:
            events.append(
                {
                    "event_time": float(peak["time"]),
                    "score": round(score, 3),
                    "confidence": round(score, 3),
                    "keyword_score": 0.0,
                    "volume_peak_score": float(peak.get("score", 0)),
                    "event_type": "audio_peak",
                    "reason": "检测到明显音量峰值",
                    "asr_text": "",
                    "subtitle_text": "",
                }
            )

    if not events and duration > 0:
        midpoint = min(duration, max(0.0, duration / 2))
        events.append(
            {
                "event_time": midpoint,
                "score": 0.55,
                "confidence": 0.55,
                "keyword_score": 0.0,
                "volume_peak_score": 0.0,
                "event_type": "fallback",
                "reason": "未识别到高可信片段，生成中点候选片段用于调试链路",
                "asr_text": "",
                "subtitle_text": "",
            }
        )

    return build_segments(events, duration)


def score_keywords(text: str) -> tuple[float, str, list[str]]:
    lowered = text.lower()
    matched: list[str] = []
    score = 0.0
    event_type = "goal_candidate"
    for keyword, candidate_type, value in KEYWORD_RULES:
        if keyword.lower() in lowered:
            matched.append(keyword)
            if value > score:
                score = value
                event_type = candidate_type
    return score, event_type, matched


def nearest_peak_score(event_time: float, peaks: list[dict], tolerance: float = 8.0) -> float:
    nearby = [peak for peak in peaks if abs(float(peak["time"]) - event_time) <= tolerance]
    if not nearby:
        return 0.0
    return min(1.0, max(float(peak.get("score", 0)) for peak in nearby))


def build_segments(events: list[dict], duration: float) -> list[dict]:
    enriched: list[dict] = []
    for event in sorted(events, key=lambda item: item["event_time"]):
        start = max(0.0, event["event_time"] - settings.default_pre_seconds)
        end = min(duration, event["event_time"] + settings.default_post_seconds)
        enriched.append({**event, "start_time": start, "end_time": end})

    merged: list[dict] = []
    for item in enriched:
        if not merged or item["start_time"] > merged[-1]["end_time"] + settings.merge_interval_seconds:
            merged.append(item)
            continue
        current = merged[-1]
        if item["score"] > current["score"]:
            item["start_time"] = min(current["start_time"], item["start_time"])
            item["end_time"] = max(current["end_time"], item["end_time"])
            item["reason"] = merge_text(current.get("reason"), item.get("reason"))
            item["asr_text"] = merge_text(current.get("asr_text"), item.get("asr_text"))
            item["subtitle_text"] = merge_text(current.get("subtitle_text"), item.get("subtitle_text"))
            merged[-1] = item
        else:
            current["start_time"] = min(current["start_time"], item["start_time"])
            current["end_time"] = max(current["end_time"], item["end_time"])
            current["reason"] = merge_text(current.get("reason"), item.get("reason"))
            current["asr_text"] = merge_text(current.get("asr_text"), item.get("asr_text"))
            current["subtitle_text"] = merge_text(current.get("subtitle_text"), item.get("subtitle_text"))
    return [dict(item, segment_index=index) for index, item in enumerate(merged, start=1)]


def merge_text(left: str | None, right: str | None) -> str:
    parts = [part for part in [left, right] if part]
    return "；".join(parts)
