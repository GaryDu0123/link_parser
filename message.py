"""把解析结果变成 QQ 消息"""
import base64
from pathlib import Path
from typing import List

from nonebot import Message, MessageSegment

from . import settings
from .parsers import ImageContent, ParseResult, VideoContent
from .parsers.utils import truncate


def _body(result: ParseResult) -> List[str]:
    title = (result.title or "").strip()
    text = (result.text or "").strip()
    if not text:
        text = "\n".join(g for g in result.graphics if isinstance(g, str))
    lines = []
    if title and not text.startswith(title):
        lines.append(title)
    if text:
        lines.append(truncate(text))
    if result.card:
        lines.append(result.card)
    return lines


def render_text(result: ParseResult, notes: List[str], show_link: bool) -> str:
    lines = _body(result)
    # card 中已经有作者
    if result.author and lines != [result.card]:
        lines.insert(0, result.author)
    if show_link and result.link and result.card:
        lines.insert(-1, result.link)
    if result.repost:
        lines += [f"\n转发自 {result.repost.author or '未知用户'}", *_body(result.repost)]
    if notes:
        lines.append("\n" + "\n".join(notes))
    if show_link and result.link and not result.card:
        lines.append(result.link)
    return "\n".join(lines)


def _all_contents(result: ParseResult):
    contents = result.contents + [g for g in result.graphics if isinstance(g, ImageContent)]
    return contents + (_all_contents(result.repost) if result.repost else [])


def images_of(result: ParseResult) -> List[ImageContent]:
    return [c for c in _all_contents(result) if isinstance(c, ImageContent)]


def videos_of(result: ParseResult) -> List[VideoContent]:
    return [c for c in _all_contents(result) if isinstance(c, VideoContent)]


def text_segment(text: str) -> MessageSegment:
    # 使用消息段而非字符串, 正文中的 CQ 码才不会被解析
    return MessageSegment.text(text)


def image_segment(image: bytes) -> MessageSegment:
    return MessageSegment.image("base64://" + base64.b64encode(image).decode())


def video_segment(path: str) -> MessageSegment:
    if settings.VIDEO_BY == "base64":
        return MessageSegment.video("base64://" + base64.b64encode(Path(path).read_bytes()).decode())
    return MessageSegment.video(Path(path).as_uri())


def forward_nodes(images: List[bytes], name: str, uid: int) -> List[dict]:
    return [
        {
            "type": "node",
            "data": {"name": name, "uin": str(uid), "user_id": str(uid), "content": Message(image_segment(image))},
        }
        for image in images
    ]
