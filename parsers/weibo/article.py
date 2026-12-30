from msgspec import Struct
from msgspec.json import Decoder


class UserInfo(Struct):
    screen_name: str


class Data(Struct):
    title: str
    content: str
    userinfo: UserInfo


class Detail(Struct):
    msg: str
    data: Data


decoder = Decoder(Detail)
