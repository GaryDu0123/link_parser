from re import sub
from typing import Dict

from msgspec import Struct
from msgspec.json import Decoder


class User(Struct):
    name: str


class Reward(Struct):
    user: User


class PlayInfo(Struct):
    title: str
    text: str
    reward: Reward
    cover_image: str
    stream_url: str
    urls: Dict[str, str]
    duration_time: float

    @property
    def clean_text(self) -> str:
        return sub(r"<[^>]*>", "", self.text).replace("\n\n", "").strip()

    @property
    def cover_url(self) -> str:
        return "https:" + self.cover_image

    @property
    def video_url(self) -> str:
        url = next(iter(self.urls.values()), None)
        return "https:" + url if url else self.stream_url


class Data(Struct):
    Component_Play_Playinfo: PlayInfo


class DataWrapper(Struct):
    data: Data


decoder = Decoder(DataWrapper)
