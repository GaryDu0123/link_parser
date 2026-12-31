from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple

from .. import settings
from .data import Platform

_BEIJING = timezone(timedelta(hours=8))


def truncate(text: str) -> str:
    return text if len(text) <= settings.MAX_TEXT else text[:settings.MAX_TEXT].rstrip() + "…"


def compact(text: str) -> str:
    """去掉空行和每行首尾的空白"""
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def split_title(text: str) -> Tuple[str, str]:
    """把第一行当作标题, 返回标题和剩下的文字"""
    title, _, rest = text.strip().partition("\n")
    return title.strip(), rest.strip()


def number(n: int) -> str:
    if n >= 100000000:
        return f"{n / 100000000:.2f}亿"
    return f"{n / 10000:.2f}万" if n >= 10000 else str(n)


def make_card(*lines: Optional[str], desc: str = "") -> str:
    """作品信息, 最后是简介的前三行"""
    intro = [line for line in desc.splitlines() if line.strip() not in ("", "-")]
    if intro:
        lines += ("简介：" + truncate("\n".join(intro[:3]) + ("……" if len(intro) > 3 else "")),)
    return "\n".join(line for line in lines if line)


def beijing_time(time: datetime) -> str:
    return time.astimezone(_BEIJING).strftime("%Y-%m-%d %H:%M:%S")


def join(*parts: Optional[str]) -> str:
    return " | ".join(part for part in parts if part)


def can_send_video(platform: Platform, duration: Optional[float]) -> bool:
    return (
        settings.SEND_VIDEO
        and platform.name not in settings.BAN_VIDEO_PLATFORMS
        and (duration or 0) <= settings.MAX_VIDEO_SECONDS
    )
