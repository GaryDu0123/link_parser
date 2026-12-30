from re import Match, Pattern, compile
from typing import Any, Callable, ClassVar, Coroutine, Dict, List, Optional, Tuple, Type

from httpx import AsyncClient

from .. import settings
from ..constants import COMMON_HEADER, IOS_HEADER
from ..exception import ParseException
from ..network import new_client
from .data import ImageContent, ParseResult, Platform, VideoContent

HandlerFunc = Callable[[Any, Match], Coroutine[Any, Any, ParseResult]]
KeyPatterns = List[Tuple[str, Pattern]]

_KEY_PATTERNS = "_key_patterns"


def handle(keyword: str, pattern: str):
    """注册处理器: 链接包含 keyword 且匹配 pattern 时调用"""

    def decorator(func: HandlerFunc) -> HandlerFunc:
        if not hasattr(func, _KEY_PATTERNS):
            setattr(func, _KEY_PATTERNS, [])
        getattr(func, _KEY_PATTERNS).append((keyword, compile(pattern)))
        return func

    return decorator


class BaseParser:
    platform: ClassVar[Platform]

    registry: ClassVar[List[Type["BaseParser"]]] = []
    _key_patterns: ClassVar[KeyPatterns]
    _handlers: ClassVar[Dict[str, HandlerFunc]]

    def __init__(self):
        self.headers = COMMON_HEADER.copy()
        self.ios_headers = IOS_HEADER.copy()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        BaseParser.registry.append(cls)
        cls._handlers = {}
        cls._key_patterns = []
        for attr_name in dir(cls):
            attr = getattr(cls, attr_name)
            if callable(attr) and hasattr(attr, _KEY_PATTERNS):
                for keyword, pattern in getattr(attr, _KEY_PATTERNS):
                    cls._handlers[keyword] = attr
                    cls._key_patterns.append((keyword, pattern))
        # 长的关键词更具体, 优先匹配
        cls._key_patterns.sort(key=lambda x: -len(x[0]))

    @classmethod
    def match(cls, text: str) -> Optional[Tuple[str, Match]]:
        for keyword, pattern in cls._key_patterns:
            if keyword in text:
                searched = pattern.search(text)
                if searched:
                    return keyword, searched
        return None

    async def parse(self, keyword: str, searched: Match) -> ParseResult:
        return await self._handlers[keyword](self, searched)

    async def parse_with_redirect(self, url: str, headers: Optional[Dict[str, str]] = None) -> ParseResult:
        """先重定向再解析"""
        redirect_url = await self.get_redirect_url(url, headers)
        matched = self.match(redirect_url) if redirect_url != url else None
        if not matched:
            raise ParseException(f"短链接已失效或不是作品链接: {url} -> {redirect_url}")
        return await self.parse(*matched)

    async def get_redirect_url(self, url: str, headers: Optional[Dict[str, str]] = None) -> str:
        """获取重定向后的 URL, 单次重定向"""
        async with self.client(headers=headers or self.headers) as client:
            response = await client.get(url)
            if response.status_code >= 400:
                response.raise_for_status()
            return response.headers.get("Location", url)

    @property
    def use_proxy(self) -> bool:
        return settings.USE_PROXY.get(self.platform.name, False)

    def client(self, **kwargs) -> AsyncClient:
        return new_client(self.use_proxy, **kwargs)

    def result(self, **kwargs) -> ParseResult:
        return ParseResult(platform=self.platform, **kwargs)

    def create_image(self, url: str) -> ImageContent:
        return ImageContent(url, self.headers, self.use_proxy)

    def create_images(self, urls: List[str]) -> List[ImageContent]:
        return [self.create_image(url) for url in urls]

    def create_video(self, url: str, cover_url: Optional[str] = None,
                     duration: Optional[float] = None) -> VideoContent:
        cover = self.create_image(cover_url) if cover_url else None
        return VideoContent(url, self.headers, self.use_proxy, cover, duration)
