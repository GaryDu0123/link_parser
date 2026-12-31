import re
from html import unescape
from re import Match
from typing import List, Optional

from msgspec import Struct
from msgspec.json import Decoder

from ..exception import ParseException
from .base import BaseParser, handle
from .data import Platform
from .utils import compact, split_title

_EMOTICONS = (2, 11)
_IMAGES = (3, 20)
_VIDEO = 5


class Content(Struct):
    type: int
    text: str = ""
    c: str = ""
    """表情名称"""
    src: str = ""


class Author(Struct):
    name: str = ""
    name_show: str = ""
    show_nickname: str = ""


class VideoInfo(Struct):
    video_url: str = ""
    thumbnail_url: str = ""
    video_duration: Optional[float] = None


class Post(Struct):
    title: str = ""
    author: Optional[Author] = None
    content: List[Content] = []
    video_info: Optional[VideoInfo] = None


class Forum(Struct):
    name: str = ""


class Data(Struct):
    forum: Optional[Forum] = None
    post_list: List[Post] = []


class Response(Struct):
    errno: int
    errmsg: str = ""
    data: Optional[Data] = None


decoder = Decoder(Response, strict=False)


def _text(contents: List[Content]) -> str:
    parts = []
    for content in contents:
        if content.type in _EMOTICONS:
            parts.append(f"[{content.c}]")
        elif content.type not in (*_IMAGES, _VIDEO):
            parts.append(content.text)
    text = unescape(re.sub(r"<br\s*/?>", "\n", "".join(parts)))
    return compact(text.replace("视频来自：百度贴吧", ""))


class TiebaParser(BaseParser):
    platform = Platform(name="tieba", display_name="贴吧")

    # https://tieba.baidu.com/p/8987191659
    @handle("baidu.com/p/", r"tiebac?\.baidu\.com/p/(?P<id>\d+)")
    async def _parse(self, searched: Match):
        # 电脑版页面需要安全验证, 手机版接口不用
        async with self.client(headers=self.ios_headers) as client:
            response = await client.get(
                "https://tieba.baidu.com/mg/p/getPbData", params={"kz": searched.group("id"), "pn": 1, "rn": 2}
            )
            response.raise_for_status()
        data = decoder.decode(response.content)
        if data.errno or not data.data or not data.data.post_list:
            raise ParseException(f"贴吧: {data.errmsg or '没有内容'} ({data.errno})")

        post = data.data.post_list[0]
        author = post.author or Author()
        forum = data.data.forum
        title, text = unescape(post.title), _text(post.content)
        if not title:
            # 帖子可以没有标题, 用正文的第一行
            title, text = split_title(text)
        result = self.result(
            author=author.show_nickname or author.name_show or author.name or "匿名",
            extra=f"贴吧：{forum.name}吧" if forum and forum.name else None,
            title=title,
            text=text,
            link=f"https://tieba.baidu.com/p/{searched.group('id')}",
        )
        for content in post.content:
            if content.type in _IMAGES and content.src:
                result.contents.append(self.create_image(content.src.replace("http://", "https://", 1)))
        video = post.video_info
        if video and video.video_url:
            result.contents.append(self.create_video(video.video_url, video.thumbnail_url, video.video_duration))
        return result
