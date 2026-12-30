# laqu.m3u 直播源聚合

从 6 个直播源抓取频道，整理成 7 个分组，去重并逐条测速后输出 `laqu.m3u`。

## 分组

| 分组 | 内容 |
| --- | --- |
| 央视 | CCTV1 ~ CCTV17（含 CCTV5+） |
| 4K | CCTV4K、CCTV8K、CCTV16 4K 及各省市 4K 频道（浙江卫视4K、东方卫视4K、深圳卫视4K 等） |
| HK | 香港本地频道（TVB、HOY、ViuTV、RTHK、Now、凤凰香港等，含香港体育台） |
| TW | 台湾频道（已归入电影/探索/体育等的台湾频道不重复进 TW） |
| 电影 | 中国大陆 / 香港 / 台湾 / 新加坡 / 美国的电影频道 |
| 探索 | 所有探索/纪录类频道（Discovery、NatGeo、BBC Earth、求索纪录等） |
| 体育 | 其余所有体育频道（临时赛事、PPV 事件流不算频道，不收） |

每个频道只进一个分组，分类优先级：央视 > 4K > 电影 > 探索 > HK > 体育 > TW。
所以 CCTV6 在央视（不在电影）、CCTV5 在央视（不在运动）、
香港电影频道在电影（不在 HK）、翡翠台 4K 在 HK（4K 组只收央视和省市频道）、
台湾的电影/探索/体育频道分别在电影/探索/体育组（不在 TW 重复出现）。

## 去重与测速

- 同一频道（繁简写法、HD/1080p、备用、字幕等后缀视为同一频道）只保留一条。
- 对每个候选链接实测：拉播放列表 → 拉第一段媒体数据测速，
  保留**能播且速度最快**的一条；全部链接测不通的频道直接丢弃。
- 输出格式：`#EXTINF:-1 tvg-id="频道名" tvg-name="频道名" tvg-logo="..." group-title="分组",频道名`，
  原源带 UA/Referer/DRM key（`#EXTVLCOPT` / `#KODIPROP`）的会一并保留，否则播不了。

> 注意：测速以运行环境为准。GitHub 机房在海外，个别源对机房 IP 有拦截
> （如 yang 源的 Cloudflare 403）或地域限制，在国内能播的链接在 GitHub 上
> 测不通时会被丢弃。某个源抓取失败时会自动跳过、继续用其余源；
> 若最终能播频道少于 50 个，脚本报错退出且不覆盖旧的 `laqu.m3u`。

## 在 GitHub 上运行

1. 新建一个 GitHub 仓库，把本目录所有文件传上去
   （`fetch.py`、`laqu.m3u`、`.github/workflows/update.yml`、本 README）。
2. 仓库 **Settings → Actions → General → Workflow permissions**
   选 **Read and write permissions** 并保存（否则提交不回仓库）。
3. 完成。之后每天**北京时间 06:00 和 17:00** 自动抓取、测速并提交更新
   （GitHub 定时任务可能延迟几分钟到几十分钟，属正常现象）。
   也可以在仓库 **Actions** 页面手动点 **Run workflow** 立即跑一次。
4. 播放器里填这个地址订阅（把用户名/仓库名换成你的）：
   `https://raw.githubusercontent.com/<用户名>/<仓库名>/main/laqu.m3u`

## 本地运行

```bash
pip install requests
python fetch.py            # 生成 laqu.m3u
```

可调环境变量：`TEST_WORKERS`（测速并发，默认 100）、
`TEST_TIMEOUT`（单次请求超时秒，默认 6）、
`MIN_CHANNELS`（输出下限，默认 50）、`OUTPUT`（输出路径）。

分类规则（频道关键词、别名表等）都在 `fetch.py` 顶部，改完提交即可，
下一次自动运行生效。
