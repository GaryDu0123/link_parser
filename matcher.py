"""从群消息里找出支持的链接"""
import json
from re import Match
from typing import NamedTuple, Optional

from nonebot import Message

from . import settings
from .parsers import BaseParser, ParseResult


class Link(NamedTuple):
    parser: BaseParser
    keyword: str
    searched: Match
    show_link: bool
    """回复中是否要带作品链接: 群友直接发链接时不用再带"""

    @property
    def text(self) -> str:
        return self.searched.group(0)

    async def parse(self) -> ParseResult:
        return await self.parser.parse(self.keyword, self.searched)


_parsers = [cls() for cls in BaseParser.registry if cls.platform.name not in settings.DISABLED_PLATFORMS]


def _card_url(data: str) -> str:
    """QQ 小程序或分享卡片中的链接"""
    try:
        meta = json.loads(data)["meta"]
    except (ValueError, KeyError, TypeError):
        return ""
    if not isinstance(meta, dict):
        return ""
    for card in meta.values():
        if isinstance(card, dict):
            url = card.get("qqdocurl") or card.get("jumpUrl")
            if isinstance(url, str) and url:
                return url
    return ""


def find_link(message: Message) -> Optional[Link]:
    for seg in message:
        if seg.type == "text":
            text = seg.data.get("text") or ""
        elif seg.type == "json":
            text = _card_url(seg.data.get("data") or "")
        else:
            continue
        for parser in _parsers:
            matched = parser.match(text)
            if matched:
                # 只发 BV 号或 av 号时, 群里也没有可以点的链接
                return Link(parser, *matched, show_link=seg.type == "json" or "." not in text)
    return None
