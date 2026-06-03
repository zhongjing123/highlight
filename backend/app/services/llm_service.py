from app.config import settings


def generate_narration(segment: dict) -> str:
    provider = settings.llm_provider.lower()
    if provider in {"openai", "qwen", "deepseek"} and settings.openai_api_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.openai_api_key, base_url=resolve_base_url(provider))
            minute = int(float(segment["event_time"]) // 60)
            prompt = (
                "你是一名激情型中文足球解说员。\n"
                "请根据下面的比赛片段信息，生成一段适合配音的中文解说。\n"
                "要求：语言有激情，有比赛现场感；长度控制在10到20秒配音时长；"
                "不要输出解释；不要编造不存在的球员名，不知道球员名就用“这名球员”；适合短视频集锦风格。\n"
                f"片段类型：{segment.get('event_type', 'goal_candidate')}\n"
                f"片段时间：{segment.get('start_time')} - {segment.get('end_time')}\n"
                f"时间点：第 {minute} 分钟\n"
                f"识别原因：{segment.get('reason', '')}\n"
                f"字幕内容：{segment.get('subtitle_text') or segment.get('asr_text', '')}\n"
                "请生成中文解说词："
            )
            response = client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {"role": "system", "content": "你是一名专业足球解说员。"},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.8,
            )
            text = response.choices[0].message.content
            if text:
                return text.strip()
        except Exception:
            pass

    return local_narration(segment)


def resolve_base_url(provider: str) -> str | None:
    if settings.openai_base_url:
        return settings.openai_base_url
    if provider == "qwen":
        return "https://dashscope.aliyuncs.com/compatible-mode/v1"
    if provider == "deepseek":
        return "https://api.deepseek.com"
    return None


def local_narration(segment: dict) -> str:
    reason = segment.get("reason") or "出现高质量进攻机会"
    base = "这一刻太精彩了！进攻在关键区域突然提速，射门果断完成，现场气氛瞬间被点燃。"
    if "点球" in reason:
        return "点球时刻压力拉满！主罚一脚决定走势，皮球奔向球门，全场的情绪在这一瞬间爆发。"
    if "绝杀" in reason:
        return "最后时刻的机会来了！这次进攻干脆果断，皮球冲向球门，比赛悬念被彻底点燃。"
    return base
