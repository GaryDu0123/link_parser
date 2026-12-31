from dataclasses import dataclass, field
from typing import Dict, List, Optional, Union


@dataclass
class MediaContent:
    url: str
    headers: Dict[str, str]
    """下载时使用的请求头"""
    use_proxy: bool


@dataclass
class ImageContent(MediaContent):
    pass


@dataclass
class VideoContent(MediaContent):
    cover: Optional[ImageContent] = None
    duration: Optional[float] = None
    """时长, 单位: 秒"""


@dataclass
class Platform:
    name: str
    """用于 settings.DISABLED_PLATFORMS"""
    display_name: str


@dataclass
class ParseResult:
    platform: Platform
    author: Optional[str] = None
    title: Optional[str] = None
    text: Optional[str] = None
    contents: List[MediaContent] = field(default_factory=list)
    """图片和视频"""
    graphics: List[Union[str, ImageContent]] = field(default_factory=list)
    """文章: 按原文顺序排列的段落和图片"""
    repost: Optional["ParseResult"] = None
    """转发或引用的内容"""
    sensitive: bool = False
    card: Optional[str] = None
    """已经排好版的作品信息, 有它时不再显示标题、作者和正文"""
    link: Optional[str] = None
    """作品链接, 只在分享小程序、卡片或 BV 号时显示"""
    cover_first: bool = False
    """视频、游戏等作品: 封面在前、文字在后; 帖子相反"""
    extra: Optional[str] = None
    """显示在作者后面的信息, 例如 "贴吧：原神吧" """
