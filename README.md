# link_parser

适用于 [HoshinoBot](https://github.com/Ice9Coffee/HoshinoBot) 的链接解析插件。群友分享作品链接或 QQ 卡片时，自动解析视频的相关信息并发到群里。

部分平台的解析移植自 [nonebot-plugin-parser](https://github.com/fllesser/nonebot-plugin-parser)，B 站视频的消息格式参考了 [analysis_bilibili](https://github.com/mengshouer/HoshinoBot-Plugins/blob/master/custom/analysis_bilibili.py)，详见[来源](#来源)。

## 效果

<table>
<tr>
<td valign="top" rowspan="2"><img src="docs/bilibili.webp" width="380" alt="分享哔哩哔哩小程序后的回复：封面、链接、标题、UP 主、播放数据和简介，视频单独发送"></td>
<td valign="top"><img src="docs/steam.webp" width="380" alt="Steam 游戏：封面、标题、开发商、价格、类型、发行日期和简介"></td>
</tr>
<tr>
<td valign="top"><img src="docs/tieba.webp" width="380" alt="贴吧帖子：标题、作者、贴吧和图片"></td>
</tr>
</table>

## 支持的平台

| 平台 | 文字 | 图片 | 视频 | 说明 |
| --- | :---: | :---: | :---: | --- |
| 哔哩哔哩 | ✅ | ✅ | ✅ | 见[下表](#哔哩哔哩) |
| 抖音 | ✅ | ✅ | ✅ | 实况图只发静态图 |
| 小红书 | ✅ | ✅ | ✅ | 链接要带 `xsec_token`，过一段时间会失效 |
| 微博 | ✅ | ✅ | ✅ | 包括转发和文章 |
| X（推特） | ✅ | ✅ | ✅ | 包括引用的贴文；数据来自 [vxtwitter](https://github.com/dylanpdx/BetterTwitFix) |
| 快手 | ✅ | ✅ | ✅ | |
| 贴吧 | ✅ | ✅ | ✅ | 只发一楼的内容 |
| 米游社 | ✅ | ✅ | ✅ | 视频优先 720P |
| 公众号 | ✅ | ✅ | | 标题、摘要和封面，没有摘要时显示正文开头 |
| Steam | ✅ | ✅ | | 封面、价格和简介；国区没有时显示美区价格 |
| YouTube | ✅ | ✅ | | 封面和视频信息；`yt-dlp` 不支持 Python 3.8，所以不发视频 |

各平台 App 分享的短链接也可以识别。

### 哔哩哔哩

除了链接和小程序卡片，单独发送 BV 号或 av 号也可以，后面可以加分 P，如 `BV1584y167sD 2`。

| 内容 | 文字 | 图片 | 视频 | 说明 |
| --- | :---: | :---: | :---: | --- |
| 视频 | ✅ | ✅ | ✅ | 优先 720P，超过大小限制时改用 360P |
| 动态、专栏 | ✅ | ✅ | ✅ | 包括转发的内容；视频动态和视频一样 |
| 番剧、电影、课程 | ✅ | ✅ | | 评分、播放量、更新时间、简介和封面 |
| 直播间 | ✅ | ✅ | | 标题、直播状态、分区和画面 |
| 收藏夹、合集、系列 | ✅ | ✅ | | 视频数量、前 10 个视频的标题和封面 |
| 用户主页 | ✅ | ✅ | | 粉丝、获赞、投稿数和头像 |
| 音频 | ✅ | ✅ | | 播放数据、简介和封面 |

## 安装

1. 在 HoshinoBot 的根目录下载本插件：

   ```
   git clone https://github.com/GaryDu0123/link_parser.git hoshino/modules/link_parser
   ```

2. 在 HoshinoBot 的 Python 环境里安装依赖：

   ```
   pip install -r hoshino/modules/link_parser/requirements.txt
   ```

3. 在 `hoshino/config/__bot__.py` 的 `MODULES_ON` 中加入：

   ```python
   'link_parser',
   ```

4. 检查 `settings.py` 中的这两项：
   - `VIDEO_BY`：QQ 端在 Docker 或另一台电脑时，改为 `"base64"`，否则发不出视频
   - `PROXY_URL`：bot 不能直接访问 X 和 YouTube 时，填上代理地址；其他平台要走代理时，在 `USE_PROXY` 中打开

5. 重启 HoshinoBot。

插件在各群默认开启。群管理员可以发送 `禁用 link-parser` 或 `启用 link-parser` 来切换。

如果装了其他 B 站解析插件，只保留一个，否则会重复回复。

## 设置

所有设置都在 `settings.py` 中，修改后重启生效。

| 设置 | 默认值 | 说明 |
| --- | --- | --- |
| **平台和网络** | | |
| `DISABLED_PLATFORMS` | `[]` | 不想解析的平台，可填的名称见 `settings.py` |
| `PROXY_URL` | `None` | 代理地址；`None` 表示使用系统代理设置 |
| `USE_PROXY` | 见 `settings.py` | 各平台是否走代理，`True` 表示走代理，`False` 表示直连。国内平台走代理容易被当成异常访问，建议直连 |
| `BILI_COOKIE`、`XHS_COOKIE` | `""` | B 站和小红书的 Cookie，经常解析失败时再填 |
| **文字和图片** | | |
| `MAX_TEXT` | `200` | 正文最多显示多少字 |
| `DIRECT_IMAGES` | `3` | 图片多于这个数量时放进合并转发 |
| `MAX_IMAGES` | `10` | 一个作品最多发多少张图片 |
| `MAX_IMAGE_MB` | `20` | 超过这个大小的图片不发送 |
| **视频** | | |
| `SEND_VIDEO` | `True` | 是否发送视频，关闭后所有平台都不发 |
| `BAN_VIDEO_PLATFORMS` | `[]` | 不发送视频的平台，只发文字和封面，如 `["douyin", "kuaishou"]` |
| `MAX_VIDEO_SECONDS`、`MAX_VIDEO_MB` | `600`、`60` | 超过时长或大小的视频不发送，只发文字和封面 |
| `MAX_VIDEOS` | `2` | 一个作品最多发几个视频 |
| `VIDEO_BY` | `"path"` | 视频怎么交给 QQ 端：`"path"` 传文件路径，`"base64"` 直接传内容，更占内存 |
| `CACHE_HOURS` | `6` | 下载的视频保留多少小时 |
| **其他** | | |
| `REPEAT_SECONDS` | `300` | 同一个群里，同一个链接多少秒内不重复解析 |
| `SEND_SENSITIVE` | `False` | 是否发送 X 敏感贴文和 Steam 成人游戏的图片、视频。开启后 bot 有被封号的风险 |

## 没有反应怎么办

解析失败，或者视频太长、太大、下载失败时，群里都不会有提示。可以按下面的顺序检查：

1. 本群是否启用了 `link-parser`。
2. 同一个链接是否在 5 分钟内发过。
3. 走代理的平台：先看 `PROXY_URL` 填的代理是否在运行，再看 `USE_PROXY` 中有没有打开该平台。
4. 日志中 `link-parser` 的记录：
   - “被 B 站风控”：在 `BILI_COOKIE` 中填上 `SESSDATA=...` 再试
   - “页面中没有文章”：微信返回了异常页面，后面会附上页面上的文字
   - “环境异常”：短时间内访问公众号太多，微信要求验证，过一段时间再试
   - 有封面但没有视频：先看平台是否写进了 `BAN_VIDEO_PLATFORMS`，再看是否有“视频太大”“视频下载失败”或“消息发送失败”

平台改版也会让解析失效。在 HoshinoBot 的根目录运行下面的命令，可以检查指定的链接，不会发送 QQ 消息：

```
python hoshino/modules/link_parser/tools/check_links.py 链接
```

不填链接时，检查 `tools/links.txt` 中的全部链接。

## 来源

抖音、小红书、微博、X 和快手的解析移植自 [nonebot-plugin-parser](https://github.com/fllesser/nonebot-plugin-parser)，感谢原作者。

B 站视频的消息格式参考了 [mengshouer/HoshinoBot-Plugins](https://github.com/mengshouer/HoshinoBot-Plugins) 中的 [`analysis_bilibili.py`](https://github.com/mengshouer/HoshinoBot-Plugins/blob/master/custom/analysis_bilibili.py)。

## 许可证

[MIT](LICENSE)
