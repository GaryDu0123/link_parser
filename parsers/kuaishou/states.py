from random import choice
from typing import Dict, List, Optional

from msgspec import Struct, field
from msgspec.json import Decoder


class CdnUrl(Struct):
    cdn: str = ""
    url: Optional[str] = None


class Atlas(Struct):
    cdn_list: List[CdnUrl] = field(name="cdnList", default_factory=list)
    img_route_list: List[str] = field(name="list", default_factory=list)

    @property
    def img_urls(self) -> List[str]:
        if not self.cdn_list:
            return []
        cdn = choice(self.cdn_list).cdn
        return [f"https://{cdn}/{url.lstrip('/')}" for url in self.img_route_list]


class ExtParams(Struct):
    atlas: Optional[Atlas] = None


class Photo(Struct):
    caption: str = ""
    duration: int = 0
    """单位: 毫秒"""
    user_name: str = field(default="", name="userName")
    cover_urls: List[CdnUrl] = field(name="coverUrls", default_factory=list)
    main_mv_urls: List[CdnUrl] = field(name="mainMvUrls", default_factory=list)
    ext_params: Optional[ExtParams] = None

    @property
    def name(self) -> str:
        return self.user_name.replace("\u3164", "").strip()

    @property
    def cover_url(self) -> Optional[str]:
        return choice(self.cover_urls).url if self.cover_urls else None

    @property
    def video_url(self) -> Optional[str]:
        return choice(self.main_mv_urls).url if self.main_mv_urls else None

    @property
    def img_urls(self) -> List[str]:
        return self.ext_params.atlas.img_urls if self.ext_params and self.ext_params.atlas else []


class TusjohData(Struct):
    photo: Optional[Photo] = None


decoder = Decoder(Dict[str, TusjohData])
