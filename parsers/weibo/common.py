from html import unescape
from re import sub
from typing import List, Optional

from msgspec import Struct
from msgspec.json import Decoder


class LargeInPic(Struct):
    url: str


class Pic(Struct):
    large: LargeInPic


class Urls(Struct):
    mp4_720p_mp4: Optional[str] = None
    mp4_hd_mp4: Optional[str] = None
    mp4_ld_mp4: Optional[str] = None


class PagePic(Struct):
    url: str


class MediaInfo(Struct):
    duration: Optional[float] = None


class PageInfo(Struct):
    title: Optional[str] = None
    media_info: Optional[MediaInfo] = None
    urls: Optional[Urls] = None
    page_pic: Optional[PagePic] = None


class User(Struct):
    screen_name: str


class WeiboData(Struct):
    text: str
    user: Optional[User] = None
    """原微博已删除时没有作者"""
    pics: Optional[List[Pic]] = None
    page_info: Optional[PageInfo] = None
    retweeted_status: Optional["WeiboData"] = None

    @property
    def title(self) -> Optional[str]:
        return self.page_info.title if self.page_info else None

    @property
    def text_content(self) -> str:
        text = self.text.replace("<br />", "\n")
        text = unescape(sub(r"<[^>]*>", "", text))
        return sub(r"\n\s*\n", "\n", text)

    @property
    def cover_url(self) -> Optional[str]:
        if self.page_info and self.page_info.page_pic:
            return self.page_info.page_pic.url
        return None

    @property
    def video_url(self) -> Optional[str]:
        urls = self.page_info.urls if self.page_info else None
        return (urls.mp4_720p_mp4 or urls.mp4_hd_mp4 or urls.mp4_ld_mp4) if urls else None

    @property
    def duration(self) -> Optional[float]:
        if self.page_info and self.page_info.media_info:
            return self.page_info.media_info.duration
        return None

    @property
    def image_urls(self) -> List[str]:
        return [x.large.url for x in self.pics or []]


class WeiboResponse(Struct):
    data: Optional[WeiboData] = None
    msg: str = ""


decoder = Decoder(WeiboResponse)
