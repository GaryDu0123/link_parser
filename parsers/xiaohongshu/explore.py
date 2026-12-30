from typing import Dict, List, Optional

from msgspec import Struct
from msgspec.json import Decoder

from .common import Video


class Image(Struct):
    urlDefault: str


class User(Struct):
    nickname: str = ""


class NoteDetail(Struct):
    user: Optional[User] = None
    """笔记不可见时没有任何内容"""
    type: str = ""
    title: str = ""
    desc: str = ""
    imageList: List[Image] = []
    video: Optional[Video] = None

    @property
    def nickname(self) -> str:
        return self.user.nickname if self.user else ""

    @property
    def image_urls(self) -> List[str]:
        return [item.urlDefault for item in self.imageList]

    @property
    def cover_url(self) -> Optional[str]:
        return self.image_urls[0] if self.imageList else None


class NoteDetailWrapper(Struct):
    note: NoteDetail


class Note(Struct):
    noteDetailMap: Dict[str, NoteDetailWrapper]


class InitialState(Struct):
    """window.__INITIAL_STATE__"""

    note: Note


decoder = Decoder(InitialState)
