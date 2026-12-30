import json
import re
from re import Match
from typing import Any, List, Optional

from bs4 import BeautifulSoup
from msgspec import Struct
from msgspec.json import Decoder

from .. import settings
from ..exception import ParseException
from .base import BaseParser, handle
from .data import Platform
from .utils import compact

# 原图经常有几 MB, 让服务器把短边缩小到 1200 并转成 jpg
_RESIZE = "?x-oss-process=image/resize,s_1200/quality,q_90/format,jpg"
_MAX_HEIGHT = 720


class PostInfo(Struct):
    subject: str = ""
    content: str = ""
    """HTML; 图片帖是 JSON"""
    structured_content: str = ""


class User(Struct):
    nickname: str = ""


class Image(Struct):
    url: str


class Resolution(Struct):
    url: str
    width: int
    height: int
    size: int


class Vod(Struct):
    cover: str = ""
    duration: int = 0
    """单位: 毫秒"""
    resolutions: List[Resolution] = []


class Post(Struct):
    post: PostInfo
    user: Optional[User] = None
    image_list: List[Image] = []
    vod_list: List[Vod] = []


class Data(Struct):
    post: Optional[Post] = None


class Response(Struct):
    retcode: int
    message: str = ""
    data: Optional[Data] = None


class Paragraph(Struct):
    insert: Any = None
    """文字, 或者图片、视频、@ 等内容"""


decoder = Decoder(Response, strict=False)
paragraphs_decoder = Decoder(List[Paragraph])


def _text(post: PostInfo) -> str:
    if post.structured_content:
        parts = []
        for paragraph in paragraphs_decoder.decode(post.structured_content):
            if isinstance(paragraph.insert, str):
                parts.append(paragraph.insert)
            elif isinstance(paragraph.insert, dict) and paragraph.insert.get("mention"):
                parts.append(f"@{paragraph.insert['mention'].get('nickname', '')} ")
        text = "".join(parts)
    elif post.content.startswith("{"):
        text = json.loads(post.content).get("describe") or ""
    else:
        text = BeautifulSoup(post.content.replace("</p>", "\n"), "html.parser").get_text()
    # 表情: _(派蒙_微笑)
    return compact(re.sub(r"_\(([^()\n]{1,30})\)", r"[\1]", text))


def _choose(resolutions: List[Resolution]) -> Optional[Resolution]:
    """不超过 720P 和大小限制的最高清晰度; 都超过时选最小的"""
    ordered = sorted(resolutions, key=lambda r: r.size)
    allowed = [
        r for r in ordered
        if min(r.width, r.height) <= _MAX_HEIGHT and r.size <= settings.MAX_VIDEO_MB * 1024 * 1024
    ]
    return allowed[-1] if allowed else ordered[0] if ordered else None


class MiyousheParser(BaseParser):
    platform = Platform(name="miyoushe", display_name="米游社")

    def __init__(self):
        super().__init__()
        self.headers["Referer"] = "https://www.miyoushe.com/"  # 接口要求

    def create_image(self, url: str):
        if "?" not in url and not url.lower().endswith(".gif"):
            url += _RESIZE
        return super().create_image(url)

    # https://www.miyoushe.com/ys/article/80607196
    # https://m.miyoushe.com/ys/#/article/80607196
    @handle("miyoushe.com/", r"miyoushe\.com/(?P<game>\w*)\S*?article/(?P<id>\d+)")
    @handle("bbs.mihoyo.com/", r"bbs\.mihoyo\.com/(?P<game>\w*)\S*?article/(?P<id>\d+)")
    async def _parse(self, searched: Match):
        async with self.client(headers=self.headers) as client:
            response = await client.get(
                "https://bbs-api.mihoyo.com/post/wapi/getPostFull",
                params={"post_id": searched.group("id"), "read": 1},
            )
            response.raise_for_status()
        data = decoder.decode(response.content)
        if data.retcode or not data.data or not data.data.post:
            raise ParseException(f"米游社: {data.message} ({data.retcode})")

        post = data.data.post
        result = self.result(
            author=post.user.nickname if post.user else None,
            title=post.post.subject,
            text=_text(post.post),
            link=f"https://www.miyoushe.com/{searched.group('game') or 'ys'}/article/{searched.group('id')}",
        )
        covers = {vod.cover for vod in post.vod_list}
        result.contents += self.create_images([i.url for i in post.image_list if i.url not in covers])
        for vod in post.vod_list:
            resolution = _choose(vod.resolutions)
            if resolution:
                result.contents.append(self.create_video(resolution.url, vod.cover, vod.duration / 1000))
        return result
