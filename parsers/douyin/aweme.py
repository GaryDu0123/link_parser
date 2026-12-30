from typing import List, Optional

from msgspec import Struct
from msgspec.json import Decoder


class Addr(Struct):
    uri: str

    @property
    def url(self) -> str:
        return f"https://aweme.snssdk.com/aweme/v1/play/?video_id={self.uri}&ratio=720p&line=0"


class UrlList(Struct):
    url_list: List[str]


class Author(Struct):
    nickname: str


class Video(Struct):
    cover: UrlList
    play_addr: Addr
    duration: int = 0
    """单位: 毫秒"""
    cover_original_scale: Optional[UrlList] = None

    @property
    def cover_url(self) -> Optional[str]:
        urls = (self.cover_original_scale or self.cover).url_list
        return urls[-1] if urls else None


class Image(Struct):
    url_list: List[str]


class ShareInfo(Struct):
    share_desc: str = ""
    share_desc_info: str = ""

    @property
    def text(self) -> str:
        return self.share_desc_info.replace(f"#{self.share_desc}#", "", 1)


class Aweme(Struct):
    author: Author
    share_info: ShareInfo
    images: Optional[List[Image]] = None
    video: Optional[Video] = None


class Response(Struct):
    aweme_detail: Optional[Aweme] = None


decoder = Decoder(Response)
