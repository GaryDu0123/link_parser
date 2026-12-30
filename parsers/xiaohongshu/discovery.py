from typing import List, Optional

from msgspec import Struct
from msgspec.json import Decoder

from .common import Video


class Image(Struct):
    url: str
    urlSizeLarge: Optional[str] = None


class User(Struct):
    nickName: str = ""


class NoteData(Struct):
    user: User
    type: str = ""
    title: str = ""
    desc: str = ""
    imageList: List[Image] = []  # 有水印
    video: Optional[Video] = None

    @property
    def nickname(self) -> str:
        return self.user.nickName

    @property
    def image_urls(self) -> List[str]:
        return [item.url for item in self.imageList]


class NormalNotePreloadData(Struct):
    imagesList: List[Image] = []  # 无水印, 但只有一张, 用于视频封面


class NoteDataWrapper(Struct):
    noteData: Optional[NoteData] = None
    """笔记不可见时没有"""


class NoteDataContainer(Struct):
    data: NoteDataWrapper
    normalNotePreloadData: Optional[NormalNotePreloadData] = None


class InitialState(Struct):
    noteData: NoteDataContainer

    @property
    def cover_url(self) -> Optional[str]:
        preload = self.noteData.normalNotePreloadData
        note = self.noteData.data.noteData
        images = (preload.imagesList if preload else None) or (note.imageList if note else None)
        return (images[0].urlSizeLarge or images[0].url) if images else None


decoder = Decoder(InitialState)
