from typing import List, Optional

from msgspec import Struct


class StreamItem(Struct):
    masterUrl: str
    duration: int = 0
    """单位: 毫秒"""


class Stream(Struct):
    h264: Optional[List[StreamItem]] = None
    h265: Optional[List[StreamItem]] = None
    av1: Optional[List[StreamItem]] = None
    h266: Optional[List[StreamItem]] = None


class Media(Struct):
    stream: Stream


class Video(Struct):
    media: Media

    @property
    def stream(self) -> Optional[StreamItem]:
        # h264 有水印, 但所有 QQ 客户端都能播放; h265 无水印
        s = self.media.stream
        for items in (s.h265, s.h264, s.av1, s.h266):
            if items:
                return items[0]
        return None
