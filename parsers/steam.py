from html import unescape
from re import Match
from typing import Dict, List, Optional

from msgspec import Struct
from msgspec.json import Decoder

from ..exception import ParseException
from .base import BaseParser, handle
from .data import Platform
from .utils import join, make_card

# 国区买不到的游戏改查美区
_REGIONS = ("cn", "us")
# Steam 的内容标记: 3 仅限成人的色情内容, 4 频繁出现的裸露或色情内容
_SENSITIVE = {3, 4}


class Price(Struct):
    final_formatted: str
    initial_formatted: str = ""
    """没有打折时为空"""
    discount_percent: int = 0


class ReleaseDate(Struct):
    coming_soon: bool = False
    date: str = ""


class Genre(Struct):
    description: str


class ContentDescriptors(Struct):
    ids: List[int] = []


class App(Struct):
    name: str
    header_image: str = ""
    short_description: str = ""
    is_free: bool = False
    price_overview: Optional[Price] = None
    release_date: Optional[ReleaseDate] = None
    developers: List[str] = []
    genres: List[Genre] = []
    content_descriptors: Optional[ContentDescriptors] = None


class AppDetails(Struct):
    success: bool
    data: Optional[App] = None


decoder = Decoder(Optional[Dict[str, AppDetails]], strict=False)


def _release(app: App) -> Optional[str]:
    release = app.release_date
    if not release or not release.date:
        return None
    return f"发行日期：{release.date}" + ("（未发售）" if release.coming_soon else "")


def _price(app: App) -> str:
    price = app.price_overview
    if price:
        text = price.final_formatted.replace("¥ ", "¥")
        if price.discount_percent:
            text += f"（-{price.discount_percent}%，原价 {price.initial_formatted.replace('¥ ', '¥')}）"
        return text
    if app.is_free:
        return "免费"
    return "价格尚未公布" if app.release_date and app.release_date.coming_soon else "无法单独购买"


class SteamParser(BaseParser):
    platform = Platform(name="steam", display_name="Steam")

    # https://store.steampowered.com/app/1245620/ELDEN_RING/
    @handle("steampowered.com/", r"store\.steampowered\.com/(?:agecheck/)?app/(?P<id>\d+)")
    # https://s.team/a/1245620
    @handle("s.team/a/", r"(?<![\w.-])s\.team/a/(?P<id>\d+)")
    async def _parse(self, searched: Match):
        app = await self._get_app(searched.group("id"))
        genres = "、".join(genre.description for genre in app.genres)
        result = self.result(
            card=make_card(
                f"标题：{app.name}",
                f"开发商：{'、'.join(app.developers)}" if app.developers else None,
                f"价格：{_price(app)}",
                join(f"类型：{genres}" if genres else None, _release(app)),
                desc=unescape(app.short_description),
            ),
            link=f"https://store.steampowered.com/app/{searched.group('id')}",
            cover_first=True,
            sensitive=bool(app.content_descriptors and _SENSITIVE & set(app.content_descriptors.ids)),
        )
        if app.header_image:
            result.contents.append(self.create_image(app.header_image))
        return result

    async def _get_app(self, app_id: str) -> App:
        async with self.client(headers=self.headers) as client:
            for region in _REGIONS:
                response = await client.get(
                    "https://store.steampowered.com/api/appdetails",
                    params={"appids": app_id, "l": "schinese", "cc": region},
                )
                response.raise_for_status()
                details = (decoder.decode(response.content) or {}).get(app_id)
                if details and details.data:
                    return details.data
        raise ParseException(f"Steam: 没有找到 {app_id}, 可能已经下架或需要登录才能查看")
