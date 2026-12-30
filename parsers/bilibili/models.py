from typing import Any, Dict, List, Optional

from msgspec import Struct


class Owner(Struct):
    name: str = ""


# ---------- 视频 ----------

class VideoStat(Struct):
    view: int = 0
    danmaku: int = 0
    favorite: int = 0
    like: int = 0
    coin: int = 0
    reply: int = 0


class VideoPage(Struct):
    cid: int
    part: str = ""
    duration: int = 0
    """单位: 秒"""


class VideoInfo(Struct):
    aid: int
    bvid: str
    title: str
    pic: str
    owner: Owner
    stat: VideoStat
    pubdate: int
    pages: List[VideoPage] = []
    desc: str = ""
    redirect_url: Optional[str] = None
    """番剧、电影等的播放页"""


class PlayFile(Struct):
    url: str
    size: int = 0


class PlayUrl(Struct):
    durl: List[PlayFile] = []


# ---------- 番剧和课程 ----------

class Rating(Struct):
    score: float = 0


class NewEpisode(Struct):
    desc: str = ""


class SeasonStat(Struct):
    views: int = 0
    follow_text: str = ""


class Episode(Struct):
    id: int
    cover: str = ""
    share_copy: str = ""


class Season(Struct):
    title: str
    cover: str
    season_id: int = 0
    type: int = 0
    season_title: str = ""
    evaluate: str = ""
    styles: List[str] = []
    rating: Optional[Rating] = None
    new_ep: Optional[NewEpisode] = None
    stat: Optional[SeasonStat] = None
    episodes: List[Episode] = []


class Media(Struct):
    season_id: int


class MediaReview(Struct):
    media: Media


class CourseOwner(Struct):
    uname: str = ""


class CourseStat(Struct):
    play_desc: str = ""


class Course(Struct):
    title: str
    cover: str
    subtitle: str = ""
    ep_count: int = 0
    up_info: Optional[CourseOwner] = None
    stat: Optional[CourseStat] = None


# ---------- 直播 ----------

class LiveRoom(Struct):
    uid: int
    title: str
    live_status: int = 0
    area_name: str = ""
    parent_area_name: str = ""
    online: int = 0
    user_cover: str = ""
    keyframe: str = ""


class Anchor(Struct):
    uname: str = ""


class AnchorInfo(Struct):
    info: Anchor


# ---------- 动态和专栏 ----------

class DynamicText(Struct):
    text: str = ""


class DynamicContent(Struct):
    desc: Optional[DynamicText] = None
    major: Optional[Dict[str, Any]] = None
    """动态附带的内容, 例如 {"type": "MAJOR_TYPE_OPUS", "opus": {...}}"""


class DynamicModules(Struct):
    module_author: Optional[Owner] = None
    module_dynamic: Optional[DynamicContent] = None


class DynamicItem(Struct):
    modules: DynamicModules
    id_str: Optional[str] = None
    orig: Optional["DynamicItem"] = None


class Dynamic(Struct):
    item: DynamicItem


class Article(Struct):
    title: str
    author_name: str = ""
    origin_image_urls: List[str] = []


# ---------- 收藏夹、合集、系列 ----------

class ListedVideo(Struct):
    title: str


class FavoriteInfo(Struct):
    title: str
    upper: Owner
    cover: str = ""
    media_count: int = 0


class Favorite(Struct):
    info: FavoriteInfo
    medias: Optional[List[ListedVideo]] = None


class CollectionMeta(Struct):
    name: str
    cover: str = ""
    description: str = ""
    total: int = 0


class Collection(Struct):
    meta: CollectionMeta
    archives: List[ListedVideo] = []


class Series(Struct):
    meta: CollectionMeta


class SeriesVideos(Struct):
    archives: Optional[List[ListedVideo]] = None


# ---------- 用户和音频 ----------

class Card(Struct):
    name: str
    face: str
    sign: str = ""


class UserCard(Struct):
    card: Card
    follower: int = 0
    like_num: int = 0
    archive_count: int = 0


class AudioStat(Struct):
    play: int = 0
    collect: int = 0


class Audio(Struct):
    title: str
    uname: str = ""
    author: str = ""
    cover: str = ""
    intro: str = ""
    duration: int = 0
    statistic: Optional[AudioStat] = None
