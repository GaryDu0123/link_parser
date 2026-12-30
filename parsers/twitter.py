from re import Match
from typing import List, Optional, Union

from msgspec import Struct
from msgspec.json import Decoder

from .base import BaseParser, handle
from .data import Platform

_PATTERN = (
    r"(?<![\w-])(?:x|twitter|vxtwitter|fxtwitter|fixupx|fixvx)\.com/"
    r"(?P<user>\w{1,20})/status/(?P<id>\d+)"
)


class MediaElement(Struct):
    type: str
    """image, video 或 gif"""
    url: str
    thumbnail_url: Optional[str] = None
    duration_millis: Optional[float] = None


class Article(Struct):
    title: Optional[str] = None


class VxTwitterResponse(Struct):
    text: str
    user_name: str
    article: Union[str, Article, None] = None
    qrt: Optional["VxTwitterResponse"] = None
    media_extended: List[MediaElement] = []
    possibly_sensitive: bool = False


decoder = Decoder(VxTwitterResponse)


class TwitterParser(BaseParser):
    platform = Platform(name="twitter", display_name="X")

    def __init__(self):
        super().__init__()
        # vxtwitter 会拦截伪装成浏览器的请求
        self.headers = {"User-Agent": "python-httpx/0.28.1"}

    # https://x.com/Fortnite/status/1904171341735178552
    @handle("x.com/", _PATTERN)
    @handle("twitter.com/", _PATTERN)
    @handle("fixupx.com/", _PATTERN)
    @handle("fixvx.com/", _PATTERN)
    async def _parse(self, searched: Match):
        async with self.client(headers=self.headers) as client:
            response = await client.get("https://api.vxtwitter.com/{user}/status/{id}".format(**searched.groupdict()))
            response.raise_for_status()
        result = self._collect_result(decoder.decode(response.content))
        result.link = "https://x.com/{user}/status/{id}".format(**searched.groupdict())
        return result

    def _collect_result(self, data: VxTwitterResponse):
        result = self.result(
            author=data.user_name,
            title=data.article.title if isinstance(data.article, Article) else data.article,
            text=data.text,
            sensitive=data.possibly_sensitive,
        )
        for media in data.media_extended:
            if media.type == "image":
                result.contents.append(self.create_image(media.url + "?format=jpg&name=orig"))
            else:
                duration = media.duration_millis / 1000 if media.duration_millis else None
                result.contents.append(self.create_video(media.url, media.thumbnail_url, duration))
        if data.qrt:
            result.repost = self._collect_result(data.qrt)
            result.sensitive = result.sensitive or result.repost.sensitive
        return result
