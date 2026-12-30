# 不想解析的平台, 可填 "bilibili" "douyin" "xiaohongshu" "weibo" "twitter" "kuaishou"
# "tieba" "weixin"(公众号) "steam" "youtube" "miyoushe"
DISABLED_PLATFORMS = []

# 代理地址, 例如 "http://127.0.0.1:7890"; None 表示使用系统代理设置
PROXY_URL = None

# 各平台是否走代理: True 走代理, False 直连。国内平台走代理容易被当成异常访问, 建议直连
USE_PROXY = {
    "bilibili": False,
    "douyin": False,
    "xiaohongshu": False,
    "weibo": False,
    "twitter": True,
    "kuaishou": False,
    "tieba": False,
    "weixin": False,
    "miyoushe": False,
    "steam": False,
    "youtube": True,
}

# 小红书 Cookie, 一般不用填; 解析经常失败时可以填上再试
XHS_COOKIE = ""

# B 站 Cookie, 一般不用填; 日志中经常出现"被 B 站风控"时, 可以填上 "SESSDATA=..." 再试
BILI_COOKIE = ""

# 正文最多显示多少字
MAX_TEXT = 200

# 一个作品最多发多少张图片; 超过 DIRECT_IMAGES 张时放进合并转发, 避免刷屏
MAX_IMAGES = 10
DIRECT_IMAGES = 3
MAX_IMAGE_MB = 20

# 是否发送视频。关闭后, 以及视频超过下面的限制时, 只发文字和封面
SEND_VIDEO = True
# 不发送视频的平台, 其他内容照常解析, 例如 ["douyin", "kuaishou"]; 名称和 DISABLED_PLATFORMS 一样
BAN_VIDEO_PLATFORMS = []
MAX_VIDEO_MB = 60
MAX_VIDEO_SECONDS = 600
# 一条贴文里有多个视频时最多发几个
MAX_VIDEOS = 2
# 视频怎么交给 QQ 端: "path" 传文件路径, 要求 QQ 端和 bot 在同一台电脑;
# "base64" 直接传内容, 更占内存, QQ 端在 Docker 或另一台电脑时用
VIDEO_BY = "path"

# X 上被标记为敏感的贴文、Steam 上的成人游戏是否发送图片和视频。在 QQ 群里发这类内容可能导致 bot 被封号
SEND_SENSITIVE = False

# 同一个群里, 同一个链接多少秒内不重复解析
REPEAT_SECONDS = 300

# 下载的视频保留多少小时
CACHE_HOURS = 6
