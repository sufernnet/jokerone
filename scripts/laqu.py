#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从多个直播源抓取频道，按 7 个分组整理、去重、测速，输出 laqu.m3u。

分组（每个频道只进一个分组，优先级从高到低）：
  1. 央视  CCTV1~CCTV17（含 CCTV5+），只从 eric 源直接提取
  2. 4K    CCTV4K、CCTV16 4K 及各省市频道的 4K 频道（浙江卫视4K 等），
           只从 eric 源直接提取（eric 源里没有 CCTV8K，所以 4K 组不再有 CCTV8K）
  3. 电影  中国大陆 / 香港 / 台湾 / 新加坡 / 美国的电影频道
           （香港电影频道归这里，不重复进 HK；CCTV6 已在央视，不重复）
  4. 探索  所有探索/纪录类频道（Discovery、NatGeo、BBC Earth、求索纪录等；
           CCTV9/CCTV10 已在央视，不重复）
  5. HK    香港本地频道（TVB、HOY、ViuTV、RTHK、Now、凤凰香港等，含香港体育台）
  6. 体育  其余所有体育频道
  7. TW    台湾频道（已归入电影/探索/体育等的台湾频道不重复进 TW）（临时赛事/PPV 事件流不算频道，不收）

去重与测速：
  同名频道（繁简、HD/1080p、备用/字幕等后缀视为同一频道）只保留一条；
  对每个候选链接实测：拉播放列表 -> 拉第一段媒体数据测速，
  保留能播且速度最快的一条；全部不能播的频道直接丢弃。
  验证较严：测最高码率档、连拉两段分片验内容、速度须够码率、
  入选链接再复测一遍，复测不过就换该频道的下一条候选。
  例外：央视/4K 是从 eric 源直接提取的，即使测速全不通也保留 eric 的第一条，
  保证频道齐全（这类链接多为组播代理，在机房测不通不代表在家里播不了）。
  注意：测速以运行环境（GitHub 机房）为准，个别源对机房 IP 有拦截/地域限制，
  在国内能播的链接在 GitHub 上测不通时会被丢弃，这是自动测速的固有取舍。

依赖 requests（GitHub Actions 里 pip install requests；没有时自动退回 urllib）。
可调环境变量：
  TEST_WORKERS   测速并发（默认 80）
  TEST_TIMEOUT   单次请求超时秒（默认 7）
  SKIP_TEST=1    跳过测速（仅调试分类用，正式运行不要开）
  MIN_CHANNELS   输出频道数低于此值则报错退出、不覆盖旧文件（默认 50）
"""

import concurrent.futures
import gzip
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import http.cookiejar
from collections import defaultdict
from datetime import datetime, timedelta, timezone

# ---------------------------------------------------------------- 源
SOURCES = {
    "yang":   "https://iptv.yang-1989.xyz/playlist.m3u",
    "eric":   "https://github.chenc.dev/raw.githubusercontent.com/CKL1211/eric/refs/heads/master/MyIPTV.m3u",
    "passwd": "https://www.mpd.cc.cd/passwd.m3u",
    "aptv":   "https://caonima.898757.xyz/sub/BDe6Mmqkwotc/playlist.m3u?profile=aptv",
    "Hrtv":   "https://hrtv.118138.xyz/tv_proxy.m3u",
    # kulao 源已按要求取消，不再抓取
}

GROUP_ORDER = ["央视", "4K", "HK", "TW", "电影", "探索", "体育"]
# 分类优先级（与输出顺序不同）：电影/探索先于 HK，避免香港电影、探索频道两边重复
CLASSIFY_PRIORITY = ["央视", "4K", "电影", "探索", "HK", "体育", "TW"]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

# ---------------------------------------------------------------- 繁简/别名
TRAD2SIMP = {
    "綫": "线", "線": "线", "臺": "台", "衛": "卫", "視": "视", "頻": "频",
    "龍": "龙", "華": "华", "東": "东", "緯": "纬", "來": "来", "鳳": "凤",
    "資": "资", "訊": "讯", "娛": "娱", "樂": "乐", "黃": "黄", "劇": "剧",
    "經": "经", "愛": "爱", "爾": "尔", "達": "达", "亞": "亚", "灣": "湾",
    "廣": "广", "國": "国", "際": "际", "體": "体", "運": "运", "動": "动",
    "紀": "纪", "錄": "录", "門": "门", "開": "开", "關": "关", "風": "风",
    "雲": "云", "場": "场", "戲": "戏", "點": "点", "綜": "综", "藝": "艺",
    "財": "财", "農": "农", "業": "业", "軍": "军", "寶": "宝", "島": "岛",
    "歡": "欢", "麼": "么", "這": "这", "裡": "里", "個": "个", "為": "为",
    "與": "与", "無": "无", "畫": "画", "俠": "侠", "粵": "粤", "語": "语",
    "聲": "声", "夢": "梦", "廠": "厂", "選": "选", "歐": "欧", "韓": "韩",
    "蘇": "苏", "峽": "峡", "創": "创", "單": "单", "獎": "奖", "識": "识",
    "嘆": "叹", "裝": "装", "養": "养", "瀾": "澜", "記": "记", "聞": "闻",
    "麥": "麦", "倫": "伦", "歷": "历", "萊": "莱", "塢": "坞",
    "實": "实", "納": "纳", "廳": "厅", "滾": "滚", "車": "车", "鏡": "镜",
    "親": "亲", "購": "购", "間": "间", "會": "会", "時": "时", "遊": "游",
    "閩": "闽", "豬": "猪", "紀實": "纪实", "旅遊": "旅游", "數": "数", "數位": "数位", "電影": "电影",
    "電視": "电视", "新聞": "新闻", "資訊": "资讯", "娛樂": "娱乐",
    "體育": "体育", "運動": "运动", "紀錄": "纪录", "頻道": "频道",
    "衛視": "卫视", "龍華": "龙华", "東森": "东森", "緯來": "纬来",
    "鳳凰": "凤凰", "無綫": "无线", "無線": "无线", "黃金": "黄金",
    "華麗": "华丽", "經典": "经典", "愛爾達": "爱尔达", "亞洲": "亚洲",
    "灣區": "湾区", "廣東": "广东", "國際": "国际", "財經": "财经",
    "農業": "农业", "軍事": "军事", "歡喜": "欢喜", "粵語": "粤语",
    "原聲": "原声", "夢工廠": "梦工厂", "歐洲": "欧洲", "韓國": "韩国",
    "戲曲": "戏曲", "綜藝": "综艺", "戲劇": "戏剧", "映畫": "映画",
    "動畫": "动画", "精選": "精选", "電視台": "电视台",
}


def to_simp(s: str) -> str:
    # 先长词后单字
    for k in sorted((k for k in TRAD2SIMP if len(k) > 1), key=len, reverse=True):
        if k in s:
            s = s.replace(k, TRAD2SIMP[k])
    return "".join(TRAD2SIMP.get(c, c) for c in s)


# 同一频道的别名 -> 统一显示名（键为归一化后的名字，见 norm_key）
ALIASES = {
    "珍珠台": "明珠台",
    "凤凰卫视": "凤凰中文",
    "凤凰中文台": "凤凰中文",
    "凤凰资讯台": "凤凰资讯",
    "凤凰香港台": "凤凰香港",
    "tvb新闻台": "无线新闻",
    "tvb无线新闻": "无线新闻",
    "无线新闻台": "无线新闻",
    "inews互动新闻台": "无线新闻",
    "rhk31": "RTHK31", "rhk32": "RTHK32", "rhk33": "RTHK33",
    "viutv1": "ViuTV",
    "中央电视台综合频道": "CCTV1",
    "中央电视台中文国际频道": "CCTV4",
    "中央电视台娱乐频道": "CCTV3",
    "中央电视台戏曲频道": "CCTV11",
    "cgtn记录频道": "CGTN纪录",
    "cgtn纪录频道": "CGTN纪录",
    "探索频道": "Discovery探索",
    "探索亚洲": "Discovery探索亚洲",
    "discoveryasia": "Discovery探索亚洲",
    "discoverychannel": "Discovery探索",
    "discovery": "Discovery探索",
    "动物星球": "Animal Planet动物星球",
    "animalplanet": "Animal Planet动物星球",
    "natgeohd": "NatGeo国家地理",
    "nationalgeographic": "NatGeo国家地理",
    "国家地理": "NatGeo国家地理",
    "natgeowild": "NatGeo Wild",
    "natgeowildhd": "NatGeo Wild",
    "bbcearthhd": "BBC Earth",
    "history历史频道": "History历史",
    "纬来体育台": "纬来体育",
    "东森电影台": "东森电影",
    "龙华电影台": "龙华电影",
    "龙华洋片台": "龙华洋片",
    "靖天电影台": "靖天电影",
    "天映频道": "天映电影",
    "天映经典频道": "天映经典",
    "celestialmovies": "天映电影",
    "celestialmovieshd": "天映电影",
    "美亚电影台": "美亚电影",
    "中国电影频道": "中国电影",
    "now新闻台": "Now新闻",
    "now新聞台": "Now新闻",
    "hoy资讯台": "HOY资讯台",
    "hoy国际财经台": "HOY国际财经台",
    "hoy76": "HOY国际财经台", "hoy77": "HOY TV", "hoy78": "HOY资讯台",
    "hoytv": "HOY TV", "viutvsix": "ViuTV6",
    "粤语片": "TVB粤语片",
    "mycinemaeurope我的欧洲电影": "My Cinema Europe",
    "电影原声cmusic": "CMusic",
    "history": "History历史", "history历史": "History历史",
    "animalplaneteng": "Animal Planet动物星球",
    "discoveryturbotv": "Discovery Turbo",
    "tvb星河xinghe": "TVB星河",
    "电影原声台cmusic": "CMusic",
    "rockactions": "ROCK Action",
    "hbosignaturetaiwan": "HBO Signature",
    "cctv世界地理": "世界地理",
    "亚洲旅游tlcasia": "亚洲旅游",
    "viu6": "ViuTV6",
    "j2": "J2",
    "eurosport": "Eurosport 1",
    "spotv2": "SPOTV 2",
    "央视台球": "央视台球",
    "高尔夫网球": "高尔夫网球",
    "tvbsnews新闻": "TVBS新闻",
    "三立inews": "三立新闻",
    "台视": "台视综合",
    "东森财经新闻": "东森财经",
    "寰宇新闻台湾": "寰宇新闻",
    "大爱电视": "大爱1台",
    "大爱1": "大爱1台", "大爱2": "大爱2台",
    "好消息2": "好消息2台",
    "三立新闻inews": "三立新闻",
    "原住民": "原住民族电视台", "原住民电视": "原住民族电视台",
    "原住民族电视": "原住民族电视台",
    "klt靖天国际": "靖天国际",
    "nicetv靖天欢乐": "靖天欢乐台",
}

# ---------------------------------------------------------------- 名称清洗
_JUNK_RE = [
    re.compile(r"\[[^\]]*\]"),                       # [Not 24/7] 等
    re.compile(r"【[^】]*】"),
    re.compile(r"「[^」]*」"),                        # 「字幕」「新加坡」等
    re.compile(r"\(\s*(back\s*up|backup|备用|備用|备|備)[^)]*\)", re.I),
    re.compile(r"\(\s*\d{3,4}p\s*\)", re.I),          # (1080p)
    re.compile(r"\(\d+\)$"),                            # (125) 等编号后缀
    re.compile(r"\(\s*(hd|fhd|sd|eng)\s*\)", re.I),
    re.compile(r"\b(1080p|720p|540p|480p|360p)\b", re.I),
    re.compile(r"\b(FHD|HD|SD)\b", re.I),
    re.compile(r"(高清|超高清|标清)$"),
    re.compile(r"\s*(backup|back\s*up|备用|備用)\s*\d*$", re.I),
    re.compile(r"\s+"),
]


def clean_name(name: str) -> str:
    s = to_simp(name.strip())
    s = s.replace("＋", "+").replace("－", "-").replace("—", "-")
    for junk in (" ETTV Movie", " ETTV Western", " Lunghua Western",
                 "Celestial Movies", " Xing He", " ETTV News",
                 " ETTV Business", " ETTV Metro", " ETTV Drama",
                 " CTI News", " CTI Entertaiment", " CTI Metro",
                 " GTV First", " GTV Metro", " GTV Drama",
                 " GTV Entertainment", " Sanli Taiwan", " Sanli Metro",
                 " Lunghua Drama", " Yoyo TV", " FTV News", " TTV News",
                 " TTV", " CTS", " CTV"):
        s = s.replace(junk, "")
    s = s.replace("SUPER直播", "SUPER 直播")
    for rx in _JUNK_RE[:-1]:
        s = rx.sub("", s)
    s = re.sub(r"\s+", " ", s).strip(" -_|")
    return s


def norm_key(name: str) -> str:
    """去重键：繁简统一、去标点空格、去台/频道/channel 后缀、别名归一。"""
    s = clean_name(name).lower()
    s = re.sub(r"^cctv[- ](?=[^0-9])", "", s)   # CCTV-央视台球 = 央视台球
    s = re.sub(r"\s+tv$", "", s)
    s = re.sub(r"[\s\-_·.|/\\()（）:：'’]+", "", s)
    s = s.replace("channel", "")
    if s in ALIASES:
        return re.sub(r"[\s\-_]+", "", ALIASES[s].lower())
    for suf in ("频道", "台"):
        if s.endswith(suf) and len(s) > len(suf) + 1:
            s = s[: -len(suf)]
            break
    # 末尾中文数字转阿拉伯数字：博斯运动一 = 博斯运动1（只转末尾，不动三立等）
    if s and s[-1] in "一二三四五六七八九":
        s = s[:-1] + str("一二三四五六七八九".index(s[-1]) + 1)
    if s in ALIASES:
        s = re.sub(r"[\s\-_]+", "", ALIASES[s].lower())
    return s


def display_name(name: str) -> str:
    s = clean_name(name)
    key = norm_key(name)
    # 别名表里有统一显示名就用它
    for k, v in ALIASES.items():
        if re.sub(r"[\s\-_]+", "", v.lower()) == key:
            return v
    return s


# ---------------------------------------------------------------- 分类规则
CCTV_RE = re.compile(r"^cctv[- ]?(\d{1,2})(\+)?", re.I)
CCTV_4K_RE = re.compile(r"^cctv[- ]?(4k|8k)\b", re.I)
CCTV16_4K_RE = re.compile(r"^cctv[- ]?16\s*4k", re.I)

PROVINCES = ("北京 天津 上海 重庆 河北 山西 辽宁 吉林 黑龙江 江苏 浙江 安徽 福建 江西 "
             "山东 河南 湖北 湖南 广东 广西 海南 四川 贵州 云南 陕西 甘肃 青海 "
             "内蒙古 西藏 宁夏 新疆 深圳 广州 南京 杭州 成都 武汉 西安 青岛 大连 "
             "厦门 宁波 苏州 长沙 郑州 合肥 福州 济南 沈阳 哈尔滨 长春 石家庄 "
             "太原 南昌 贵阳 昆明 兰州 海口 南宁 呼和浩特 乌鲁木齐 银川 西宁 拉萨").split()

HK_NAME_KEYS = [
    "翡翠台", "明珠台", "珍珠台", "tvb", "无线新闻", "无线财经", "无线卫星",
    "hoy", "viutv", "rthk", "rhk3", "now新闻", "now财经", "now sports",
    "凤凰香港", "凤凰中文", "凤凰资讯", "凤凰卫视", "千禧经典", "华丽翡翠",
    "黄金华剧", "黄金翡翠", "华语剧", "亚洲剧台", "娱乐新闻台", "super free",
    "mytv super", "super sports", "创世电视", "popc", "j2", "j 2",
    "inews互动", "功夫台", "功夫粤", "星河", "奖门人", "now华剧", "华剧台",
    "粤语片",  # 电影优先，实际会先进电影组
]
# 出现在香港分组里、但本身是外来/国际频道的名字（不进 HK，按题材走）
HK_FOREIGN_KEYS = [
    "france", "dw", "nhk", "arirang", "tvn", "kix", "rock", "thrill",
    "love nature", "global trekker", "docsville", "pulse", "trace",
    "action hollywood", "rialto", "newsworld", "半岛", "indonesia",
    "pet club", "globetrotter", "super kids", "zoomoo", "nick",
    "concerto", "now 70s", "now 80s", "now 90s", "now rock", "天映",
    "美亚", "中国电影", "亚洲新闻", "super music", "super 金曲",
    "国际频道", "国际卫视", "大湾区卫视", "cgtn", "newtv", "new tv",
    "中央电视台", "tvbs", "三立", "云南澜湄",
]

MOVIE_CN_KEYS = [
    "电影", "影院", "洋片", "映画", "粤语片", "星影", "爆谷", "天映",
    "美亚电影", "中国电影", "chc", "华数爱电影", "iptv经典电影", "湖南电影",
    "龙华电影", "龙华洋片", "东森电影", "东森洋片", "纬来电影", "影迷数位电影",
    "amc电影", "cinemaworld", "mycinemaeurope", "我的欧洲电影", "cmusic",
    "catchplay", "龙祥时代", "邵氏", "成龙影院", "周星驰影院", "林正英影院",
    "精彩影视", "欧美影院", "亚洲影院", "爱院线", "靖天电影", "经典电影",
    "好莱电影", "axn电影", "axn", "hbo", "龙祥电影", "龙华经典", "thrill", "kix",
    "rock action", "scm",
]
MOVIE_EN_RE = re.compile(
    r"\b(movies?|cinema|cinemax|hbo|starz|showtime|mgm|screenpix|indieplex|"
    r"retroplex|movieplex|tcm|flix|hollywood suite|celestial|lionsgate|"
    r"hallmark movies|lifetime movies|filmRise)\b", re.I)
# 英文电影频道若带这些地区后缀，说明不是美国版，排除
FOREIGN_SUFFIX_RE = re.compile(
    r"\b(UK|FR|DE|IT|CA|AU|NZ|JP|KR|PL|ES|BG|RO|CH|DK|SE|NO|FI|NL|BE|AT|"
    r"IE|PT|GR|TR|IN|MY|SG|HK|TW|TH|VN|ID|PH|BR|MX|AR|CL|CO|PE|ZA|AE|SA)\s*$")

DISCOVERY_KEYS = [
    "探索", "discovery", "求索纪录", "求索动物", "natgeo", "national geographic",
    "国家地理", "bbc earth", "history", "历史频道", "animal planet", "动物星球",
    "love nature", "global trekker", "docsville", "pulse documentaries",
    "纪录", "纪实", "documentary", "smithsonian", "magellantv", "curiosity",
    "earthx", "世界地理", "达文西", "dmax", "cgtn纪录", "金鹰纪实",
    "视纳华仁", "影迷数位纪实", "亚洲旅游", "globetrotter", "ci 罪案",
    "crime & investigation", "野生动物",
]

SPORT_KEYS = [
    "体育", "sport", "espn", "bein", "dazn", "eurosport", "足球", "篮球",
    "网球", "高尔夫", "台球", "乒乓", "羽毛球", "赛车", "motogp", "ufc",
    "wwe", "nba", "nfl", "nhl", "mlb", "golf channel", "tennis channel",
    "博斯", "elta", "爱尔达体育", "纬来体育", "五星体育", "广东体育",
    "劲爆体育", "风云足球", "睛彩竞技", "睛彩篮球", "武术世界", "围棋",
    "澳门体育", "智林体育", "时尚运动", "运动台", "esports", "supersports",
    "spotv", "spo tv", "arena sport", "sky sport", "tnt sport", "fox sport",
    "stan sport", "premier sport", "canal+ sport", "canal+ foot",
    "sportsnet", "tsn", "msg", "yes network", "altitude sports",
    "big ten", "sec network", "acc network", "red bull tv", "pfl",
    "nascar", "fubo sports", "sportsman", "outdoor channel",
]
TW_NAME_KEYS = [
    "tvbs", "中天", "三立", "民视", "华视", "台视", "中视", "公视",
    "东森综合", "东森新闻", "东森财经", "东森戏剧", "东森幼幼", "东森超视",
    "东森购物", "八大", "纬来综合", "纬来育乐", "纬来精彩", "纬来日本",
    "龙华戏剧", "龙华偶像", "龙华日韩", "龙华卡通", "靖天综合", "靖天日本",
    "靖天卡通", "靖天育乐", "靖天国际", "靖天欢乐", "靖天资讯", "靖天戏剧",
    "靖洋戏剧", "采昌影剧", "民视影剧", "公视戏剧", "金光布袋戏", "大爱",
    "好消息", "人间卫视", "客家电视", "原住民族", "原住民", "壹新闻",
    "壹电视", "寰宇新闻", "寰宇财经", "非凡新闻", "非凡商业", "年代新闻",
    "年代much", "镜电视", "国会频道", "momo亲子", "猪哥亮", "美食星球",
    "车迷tv", "爱尔达综合", "爱尔达影剧", "爱尔达戏剧", "爱尔达生活",
    "elta综合", "elta影剧", "华艺中文", "信吉", "eyetv", "新唐人",
    "经典卡通", "精选动漫", "hits频道", "sbn全球财经", "liveabc",
    "eltv", "湾声", "滚动力", "中视精彩", "靖洋卡通", "nice bingo",
    "nice tv", "klt-靖天", "靖天国际台",
]
# 出现在台湾分组里、但本身是外来/国际频道的名字（不进 TW）
TW_FOREIGN_KEYS = [
    "arirang", "阿里郎", "bloomberg", "nhk", "france", "dw", "cnbc",
    "abc australia", "outtv", "nick", "尼克", "dreamworks", "lifetime",
    "trace", "mezzo", "classica", "pet club", "luxe", "tv5monde",
    "rock", "inultra", "kmtv", "韩国娱乐", "bbc", "fashion", "mtv",
    "asia food", "半岛", "亚洲美食", "亚洲tlc", "tlc asia",
]
# 这些分组是临时赛事/事件流，不是固定频道，不收
EXCLUDE_GROUPS = ["ppv", "每天临时比赛", "咪視界", "咪视界", "测试源", "nsfw"]
# 电影只收大陆/港/台/新加坡/美国；这些地区分组里的电影频道不收
MOVIE_EXCLUDE_GROUPS = ["日本", "韩国", "马来西亚", "英国", "法国", "印度",
                        "泰国", "越南", "印度尼西亚", "印尼", "加拿大", "德国",
                        "意大利", "西班牙", "澳大利亚", "大洋洲", "欧洲"]


def classify(name: str, group: str):
    """返回分组名或 None。name/group 为原始值。"""
    raw = clean_name(name)
    low = raw.lower()
    g = to_simp(group or "")
    glow = g.lower()

    if any(k in glow for k in EXCLUDE_GROUPS):
        return None
    if re.search(r"\(\d{2}:\d{2}\s*~", raw):      # 带时间段的临时赛事
        return None

    # 1) 央视 CCTV1~17（含5+），4K 版除外，欧洲/美洲版除外
    m = CCTV_RE.match(low.replace("-", ""))
    if m and not CCTV_4K_RE.match(low) and "4k" not in low and "8k" not in low:
        num = int(m.group(1))
        rest = low[m.end():]
        if 1 <= num <= 17 and "欧洲" not in raw and "美洲" not in raw:
            return "央视"
    if raw in ("CCTV1", "CCTV2", "CCTV3", "CCTV4", "CCTV5", "CCTV5+", "CCTV6",
               "CCTV7", "CCTV8", "CCTV9", "CCTV10", "CCTV11", "CCTV12",
               "CCTV13", "CCTV14", "CCTV15", "CCTV16", "CCTV17"):
        return "央视"
    if norm_key(name) in ("cctv1", "cctv3", "cctv4", "cctv11"):
        # 中央电视台综合/娱乐/中文国际/戏曲频道等别名
        if "中央电视台" in raw:
            return "央视"

    # 2) 4K：CCTV4K/8K、CCTV16 4K、各省市 4K 频道
    if CCTV_4K_RE.match(low) or CCTV16_4K_RE.match(low):
        return "4K"
    if ("4k" in low or "uhd" in low or "超高清" in raw) and "翡翠" not in raw \
            and "明珠" not in raw and not FOREIGN_SUFFIX_RE.search(raw):
        if "卫视" in raw or raw.startswith("bestv") or "广东4k" in low \
                or "南国都市" in raw or any(raw.startswith(p) for p in PROVINCES):
            return "4K"
    if "4k台" in glow and re.search(r"[一-鿿]", raw) and "翡翠" not in raw:
        return "4K"   # eric 源 4K台分组里的中文频道（含多彩文体、BesTV4K 等）

    # 3) 电影（大陆/香港/台湾/新加坡/美国）
    foreign_en = bool(FOREIGN_SUFFIX_RE.search(raw)) and not re.search(r"[一-鿿]", raw)
    if not foreign_en and raw.lower() != "ctv movies" \
            and not any(k in g for k in MOVIE_EXCLUDE_GROUPS):
        is_drama = any(k in raw for k in ("剧集", "戏剧", "影剧", "电视剧", "华剧", "剧场")) \
            and "电影" not in raw
        if not is_drama:
            if any(k in low for k in MOVIE_CN_KEYS):
                return "电影"
            if MOVIE_EN_RE.search(raw) and not FOREIGN_SUFFIX_RE.search(raw):
                # 英文电影频道：只在美国/精选/电影/香港平台/台湾等分组里收，
                # 避免把其他国家的同名频道误收
                if any(k in g for k in ("美国", "精选", "电影", "香港", "台湾",
                                        "新加坡", "港澳台", "mytvsuper", "Juli")) \
                        or "电影" in g or glow in ("",):
                    return "电影"
            if "电影频道" in g and not FOREIGN_SUFFIX_RE.search(raw):
                return "电影"   # aptv 电影频道分组（已排除 UK/FR 等后缀）
            if raw in ("AMC", "IFC", "HDNet Movies", "Sony Movie Channel") \
                    and "美国" in g:
                return "电影"

    # 4) 探索
    if raw.upper() == "CI" or any(k in low for k in DISCOVERY_KEYS):
        return "探索"
    if "纪录片频道" in g:
        return "探索"

    # 5) HK 香港本地频道（TVBS 是台湾台，不算 HK）
    if "tvbs" not in low and any(k in low for k in HK_NAME_KEYS):
        return "HK"
    if ("香港" in g or "mytvsuper" in glow) and \
            not any(k in low for k in HK_FOREIGN_KEYS):
        return "HK"

    # 6) 体育
    if any(k in g for k in ("体育", "運動", "运动")) or "sport" in glow \
            or "nba" in glow:
        return "体育"
    if any(k in low for k in SPORT_KEYS):
        return "体育"

    # 7) TW 台湾频道（电影/探索/体育/HK 已在上面分走，这里只收其余台湾频道；
    #    台湾分组里夹带的外来频道不收）
    if not any(k in low for k in TW_FOREIGN_KEYS):
        if "台湾" in g or "台灣" in group:
            return "TW"
        if any(k in low for k in TW_NAME_KEYS):
            return "TW"

    return None


def canonical_display(name: str, group: str) -> str:
    raw = clean_name(name)
    low = raw.lower()
    if CCTV_4K_RE.match(low):
        return "CCTV" + CCTV_4K_RE.match(low).group(1).upper()
    if CCTV16_4K_RE.match(low):
        return "CCTV16 4K"
    m = CCTV_RE.match(low.replace("-", ""))
    if m and "4k" not in low and "8k" not in low:
        num = int(m.group(1))
        if 1 <= num <= 17:
            return f"CCTV{num}" + ("+" if m.group(2) else "")
    key = norm_key(name)
    if re.fullmatch(r"cctv\d{1,2}\+?", key):
        return key.upper()
    return display_name(name)


# ---------------------------------------------------------------- 抓取/解析
def http_get(url, timeout=30, headers=None, max_bytes=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as r:
        try:
            data = r.read(max_bytes) if max_bytes else r.read()
        except Exception as e:
            data = getattr(e, "partial", b"") or b""
            if not data:
                raise
        if r.headers.get("Content-Encoding") == "gzip" or data[:2] == b"\x1f\x8b":
            try:
                data = gzip.decompress(data)
            except Exception:
                pass
        return r.status, r.headers.get_content_type(), data, r.geturl()


def fetch_source(name, url):
    # requests 对个别源的 chunked/gzip 响应更稳；没有 requests 时退回 urllib，
    # 并保留截断时已读到的部分（IncompleteRead.partial），取最完整的一次。
    try:
        import requests
    except ImportError:
        requests = None
    best = ""
    for attempt in range(3):
        try:
            if requests is not None:
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    r = requests.get(url, timeout=30, verify=False,
                                     headers={"User-Agent": UA})
                status, text = r.status_code, r.content.decode("utf-8", "ignore")
            else:
                status, ctype, data, _ = http_get(url, timeout=30)
                text = data.decode("utf-8", "ignore")
            if "#EXTINF" in text:
                if len(text) > len(best):
                    best = text
                # 条数足够多就直接用，避免无谓重试
                if text.count("#EXTINF") >= 20:
                    print(f"[源] {name}: OK, {text.count('#EXTINF')} 条")
                    return text
            print(f"[源] {name}: 第{attempt+1}次返回非播放列表 "
                  f"(HTTP {status}, {len(text)}B)，重试")
        except Exception as e:
            partial = getattr(e, "partial", b"") or b""
            if partial:
                text = partial.decode("utf-8", "ignore")
                if "#EXTINF" in text and len(text) > len(best):
                    best = text
            print(f"[源] {name}: 第{attempt+1}次失败 {e!r}，重试")
        time.sleep(2 * (attempt + 1))
    if best:
        print(f"[源] {name}: 用截断前读到的部分，{best.count('#EXTINF')} 条")
        return best
    print(f"[源] {name}: 放弃（其余源继续）")
    return ""


def parse_m3u(text, source):
    entries = []
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line.startswith("#EXTINF"):
            i += 1
            continue
        # 第一个引号外的逗号是属性与频道名的分隔符
        in_q, pos = False, -1
        for j, ch in enumerate(line):
            if ch == '"':
                in_q = not in_q
            elif ch == "," and not in_q:
                pos = j
                break
        attrs, name = (line[:pos], line[pos + 1:].strip()) if pos >= 0 else (line, "")
        def attr(k):
            mm = re.search(rf'{k}="([^"]*)"', attrs)
            return mm.group(1) if mm else ""
        opts, j = [], i + 1
        while j < len(lines) and lines[j].strip().startswith("#"):
            opt = lines[j].strip()
            if opt.startswith(("#EXTVLCOPT", "#KODIPROP")):
                opts.append(opt)
            j += 1
        url = lines[j].strip() if j < len(lines) else ""
        if name and url.startswith(("http://", "https://")):
            entries.append({
                "name": name, "group": attr("group-title"),
                "logo": attr("tvg-logo"), "url": url,
                "opts": opts, "source": source,
            })
        i = j + 1
    return entries


# ---------------------------------------------------------------- 测速
def _read_some(url, headers, timeout, max_bytes=262144, opener=None):
    """GET 并最多读 max_bytes，返回 (字节数, 耗时, content_type, 前缀字节, 最终URL)"""
    req = urllib.request.Request(url, headers=headers)
    t0 = time.time()
    open_fn = opener.open if opener is not None else \
        (lambda rq, timeout=timeout: urllib.request.urlopen(
            rq, timeout=timeout, context=SSL_CTX))
    with open_fn(req, timeout=timeout) as r:
        ctype = r.headers.get_content_type() or ""
        chunks, total = [], 0
        while total < max_bytes:
            try:
                chunk = r.read(min(65536, max_bytes - total))
            except Exception as e:      # IncompleteRead 等：用已读到的部分
                chunk = getattr(e, "partial", b"") or b""
                if chunk:
                    chunks.append(chunk)
                    total += len(chunk)
                break
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if time.time() - t0 > timeout + 4:
                break
        return total, time.time() - t0, ctype, b"".join(chunks), r.geturl()



def _valid_media(head: bytes, url: str, ctype: str) -> bool:
    """校验分片/流内容真的是媒体数据，而不是错误页或空壳。"""
    if len(head) < 8192:
        return False
    text = head[:512].decode("utf-8", "ignore").lstrip()
    if text.startswith(("<!DOCTYPE", "<html", "{", "#EXTM3U")):
        return False
    low = url.lower().split("?")[0]
    # MPEG-TS：同步字节 0x47，每 188 字节重复
    if head[0] == 0x47 and len(head) > 376 and head[188] == 0x47 \
            and head[376] == 0x47:
        return True
    # fMP4 / MP4：ftyp/styp/moof/sidx box
    if head[4:8] in (b"ftyp", b"styp", b"moof", b"sidx", b"free", b"skip"):
        return True
    # FLV / AAC ADTS / MP3
    if head[:3] == b"FLV" or head[:3] == b"ID3":
        return True
    if head[0] == 0xFF and (head[1] & 0xF0) in (0xF0, 0xE0):
        return True
    # 明确的媒体后缀却对不上上面的特征，判定为坏流
    if low.endswith((".ts", ".m4s", ".mp4", ".flv", ".aac", ".mp3")):
        return False
    # 无后缀的直连流：二进制占比高才算媒体
    sample = head[:4096]
    non_text = sum(1 for b in sample if b < 9 or 13 < b < 32)
    return non_text / max(len(sample), 1) > 0.05


def _url_factor(url: str) -> float:
    """稳定性权重：带 token 的跳转链接、组播代理更容易失效，排名时降权。"""
    low = url.lower()
    f = 1.0
    if low.startswith("http://"):
        f *= 0.95
    if "/rtp/" in low:
        f *= 0.7
    if "/play" in low or "token=" in low or "tid=" in low:
        f *= 0.85
    return f


def test_stream(entry, timeout=7):
    """
    严格验证，返回 (是否能播, 评分KB/s)。
    HLS：测播放器默认会选的最高码率档；加密 key 必须能拿到；
         连拉最后两段分片，两段都要下载成功且内容是真媒体；
         实测速度必须够该档码率的 1.3 倍（不知道码率时至少 60KB/s）。
    DASH(mpd)：只有带 clearkey 的才收，评分封顶，优先选 HLS 候选。
    直连流：读 512KB，校验内容与速度。
    """
    headers = {"User-Agent": UA, "Accept": "*/*"}
    for opt in entry["opts"]:
        if "http-user-agent=" in opt:
            headers["User-Agent"] = opt.split("http-user-agent=", 1)[1].strip()
        if "http-referrer=" in opt:
            headers["Referer"] = opt.split("http-referrer=", 1)[1].strip()
    url = entry["url"]
    if "/rtp/" in url:      # 组播转单播代理启动慢，给更长超时
        timeout = max(timeout, 15)
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
        urllib.request.HTTPSHandler(context=SSL_CTX))
    try:
        try:
            n, dt, ctype, head, final = _read_some(url, headers, timeout, 524288, opener)
        except Exception as e:
            if isinstance(e, TimeoutError) or "timed out" in str(e):
                raise
            time.sleep(1)   # 瞬时断连/5xx 重试一次，超时不重试（太耗时）
            n, dt, ctype, head, final = _read_some(url, headers, timeout, 524288, opener)
        if n == 0:
            return False, 0.0
        text_head = head[:4096].decode("utf-8", "ignore")
        if "#EXTM3U" in text_head or ".m3u8" in final.lower() \
                or "mpegurl" in ctype:
            playlist = head.decode("utf-8", "ignore")
            bitrate_kbps = 0
            if "#EXT-X-STREAM-INF" in playlist:
                # 解析各档码率，测最高档（播放器默认选最高档，
                # 最高档播不了/带宽不够，用户看到的就是卡或黑屏）
                variants = []
                lines = playlist.splitlines()
                for i, ln in enumerate(lines):
                    if ln.startswith("#EXT-X-STREAM-INF"):
                        m = re.search(r"BANDWIDTH=(\d+)", ln)
                        bw = int(m.group(1)) // 1000 if m else 0
                        for j in range(i + 1, len(lines)):
                            if lines[j].strip() and not lines[j].startswith("#"):
                                variants.append((bw, lines[j].strip()))
                                break
                if not variants:
                    return False, 0.0
                variants.sort(key=lambda x: x[0], reverse=True)
                bitrate_kbps, vpath = variants[0]
                vurl = urllib.parse.urljoin(final, vpath)
                vh = dict(headers)
                vh.setdefault("Referer", final)
                n2, dt2, _, head2, final2 = _read_some(vurl, vh, timeout, 524288, opener)
                playlist, final = head2.decode("utf-8", "ignore"), final2
                if "#EXTM3U" not in playlist:
                    return False, 0.0
            # DRM（Widevine/FairPlay 等）普通播放器解不了，直接判不能播
            if "EXT-X-SESSION-KEY" in playlist or "SAMPLE-AES" in playlist \
                    or "com.apple" in playlist or "widevine" in playlist.lower():
                return False, 0.0
            # AES-128 加密：key 必须能实际拿到（16 字节）
            km = re.search(r'#EXT-X-KEY:METHOD=AES-128[^\n]*URI="([^"]+)"', playlist)
            if km:
                kurl = urllib.parse.urljoin(final, km.group(1))
                kh = dict(headers)
                kh.setdefault("Referer", final)
                try:
                    kn, _, _, khead, _ = _read_some(kurl, kh, timeout, 4096, opener)
                except Exception:
                    return False, 0.0
                if kn < 16:
                    return False, 0.0
            segs = [ln.strip() for ln in playlist.splitlines()
                    if ln.strip() and not ln.startswith("#")]
            if not segs:
                return False, 0.0
            # 连拉最后两段分片，两段都必须成功且是真媒体
            # （只拉一段容易被“第一段能下、后面全挂”的源骗过）
            test_segs = segs[-2:] if len(segs) > 1 else segs[-1:]
            total_bytes, total_time = 0, 0.0
            for seg in test_segs:
                seg_url = urllib.parse.urljoin(final, seg)
                seg_headers = dict(headers)
                seg_headers.setdefault("Referer", final)
                try:
                    n3, dt3, ct3, head3, final3 = _read_some(
                        seg_url, seg_headers, timeout, 262144, opener)
                except Exception:
                    return False, 0.0
                if n3 < 32768 or not _valid_media(head3, final3, ct3):
                    return False, 0.0
                total_bytes += n3
                total_time += max(dt3, 0.05)
            speed = total_bytes / total_time / 1024     # KB/s
            need = bitrate_kbps / 8 * 1.3 if bitrate_kbps else 60
            if speed < need:
                return False, 0.0
            return True, speed * _url_factor(url)
        if "<MPD" in text_head or ".mpd" in final.lower() or "dash+xml" in ctype:
            # DASH 只有带 clearkey 的才可能在支持的播放器里播，且优先级最低
            if not any("license_key" in o for o in entry["opts"]):
                return False, 0.0
            return True, min(n / max(dt, 0.05) / 1024, 80.0) * _url_factor(url)
        # 直连流：读够量、验内容、验速度
        if ctype in ("text/html", "application/json"):
            return False, 0.0
        if n < 131072 or not _valid_media(head, final, ctype):
            return False, 0.0
        speed = n / max(dt, 0.05) / 1024
        if speed < 80:
            return False, 0.0
        return True, speed * _url_factor(url)
    except Exception:
        return False, 0.0

# ---------------------------------------------------------------- 主流程
def main():
    out_path = os.environ.get("OUTPUT", "laqu.m3u")
    workers = int(os.environ.get("TEST_WORKERS", "80"))
    timeout = float(os.environ.get("TEST_TIMEOUT", "7"))
    skip_test = os.environ.get("SKIP_TEST") == "1"
    min_channels = int(os.environ.get("MIN_CHANNELS", "50"))

    all_entries = []
    for name, url in SOURCES.items():
        text = fetch_source(name, url)
        if text:
            all_entries.extend(parse_m3u(text, name))
    print(f"[抓取] 共 {len(all_entries)} 条原始频道")
    if not all_entries:
        print("所有源都抓取失败，退出且不覆盖旧文件", file=sys.stderr)
        return 1

    # 分类 + 按 (分组, 频道) 聚合候选链接
    channels = {}          # (group, key) -> {display, candidates:[entry]}
    seen_url = set()
    for e in all_entries:
        grp = classify(e["name"], e["group"])
        if not grp:
            continue
        if grp in ("央视", "4K") and e["source"] != "eric":
            continue   # 央视/4K 只从 eric 源直接提取，不用其他源
        if e["url"] in seen_url:
            continue
        seen_url.add(e["url"])
        disp = canonical_display(e["name"], e["group"])
        key = (grp, norm_key(disp))
        ch = channels.setdefault(key, {"group": grp, "display": disp,
                                       "candidates": [], "logo": ""})
        # 显示名优先取更短、更干净的写法
        if len(disp) < len(ch["display"]):
            ch["display"] = disp
        if e["logo"] and not ch["logo"]:
            ch["logo"] = e["logo"]
        ch["candidates"].append(e)

    by_group = defaultdict(int)
    for (grp, _), ch in channels.items():
        by_group[grp] += 1
    print("[分类] 去重后频道数:", dict(by_group),
          "候选链接:", sum(len(c["candidates"]) for c in channels.values()))

    # 测速：每个候选链接都测，频道保留最快的一条；全挂则丢弃该频道
    jobs = []
    for key, ch in channels.items():
        for e in ch["candidates"]:
            jobs.append((key, e))
    results = {}
    if skip_test:
        print("[测速] SKIP_TEST=1，跳过（仅调试）")
        for key, e in jobs:
            results[id(e)] = (True, 0.0)
    else:
        print(f"[测速] 开始测 {len(jobs)} 条链接，并发 {workers}，超时 {timeout}s")
        done = 0
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = {ex.submit(test_stream, e, timeout): (key, e)
                    for key, e in jobs}
            for fut in concurrent.futures.as_completed(futs):
                key, e = futs[fut]
                try:
                    results[id(e)] = fut.result()
                except Exception:
                    results[id(e)] = (False, 0.0)
                done += 1
                if done % 200 == 0:
                    print(f"[测速] {done}/{len(jobs)}")

    # 入选链接复测：每个频道按评分从高到低逐条复测（重新拉一遍），
    # 复测通过才入选；不过就换下一条，最多试 3 条。
    # 这一步专门过滤“测速时能下、过一会儿就挂/token 失效”的链接。
    ranked = {}
    for key, ch in channels.items():
        playable = [(results.get(id(e), (False, 0))[1], e)
                    for e in ch["candidates"]
                    if results.get(id(e), (False, 0))[0]]
        playable.sort(key=lambda x: x[0], reverse=True)
        ranked[key] = playable
    chosen = {}
    if skip_test:
        for key, playable in ranked.items():
            if playable:
                chosen[key] = playable[0]
    else:
        pending = {key: 0 for key, playable in ranked.items() if playable}
        for attempt in range(3):
            if not pending:
                break
            print(f"[复测] 第{attempt+1}轮复测 {len(pending)} 个频道的入选链接")
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
                futs = {}
                for key, idx in pending.items():
                    if idx < len(ranked[key]):
                        futs[ex.submit(test_stream, ranked[key][idx][1],
                                       timeout)] = key
                next_pending = {}
                for fut in concurrent.futures.as_completed(futs):
                    key = futs[fut]
                    try:
                        ok, _ = fut.result()
                    except Exception:
                        ok = False
                    if ok:
                        chosen[key] = ranked[key][pending[key]]
                    elif pending[key] + 1 < len(ranked[key]):
                        next_pending[key] = pending[key] + 1
                pending = next_pending

    final = []
    dropped = defaultdict(int)
    for key, ch in channels.items():
        grp = key[0]
        found = chosen.get(key)
        if found is None:
            if grp in ("央视", "4K") and ch["candidates"]:
                # 直接提取：测速全不通也保留 eric 的第一条，保证频道齐全
                best = ch["candidates"][0]
                final.append({"group": grp, "display": ch["display"],
                              "url": best["url"],
                              "logo": best["logo"] or ch["logo"],
                              "opts": best["opts"], "speed": 0,
                              "source": best["source"]})
                continue
            dropped[grp] += 1
            continue
        speed, best = found
        logo = best["logo"] or ch["logo"]
        final.append({"group": grp, "display": ch["display"], "url": best["url"],
                      "logo": logo, "opts": best["opts"], "speed": speed,
                      "source": best["source"]})

    def sort_key(item):
        grp_idx = GROUP_ORDER.index(item["group"])
        name = item["display"]
        m = CCTV_RE.match(name.lower())
        if item["group"] == "央视" and m:
            return (grp_idx, 0, int(m.group(1)), 1 if m.group(2) else 0, name)
        if item["group"] == "4K":
            order = {"CCTV4K": 0, "CCTV8K": 1, "CCTV16 4K": 2}
            return (grp_idx, order.get(name, 3), 0, 0, name)
        return (grp_idx, 0, 0, 0, name.lower())

    final.sort(key=sort_key)
    counts = defaultdict(int)
    for it in final:
        counts[it["group"]] += 1
    print("[结果] 各分组能播频道:", {g: counts[g] for g in GROUP_ORDER},
          "合计", len(final))
    print("[结果] 因全部链接测不通被丢弃:", dict(dropped))

    if len(final) < min_channels:
        print(f"能播频道仅 {len(final)} 个，低于下限 {min_channels}，"
              "疑似源大面积故障，不覆盖旧文件", file=sys.stderr)
        return 1

    beijing = datetime.now(timezone(timedelta(hours=8)))
    lines = ["#EXTM3U",
             f"# laqu.m3u 生成于 {beijing:%Y-%m-%d %H:%M} 北京时间，"
             f"共 {len(final)} 个频道（已去重并测速）"]
    for it in final:
        name = it["display"].replace('"', "'")
        lines.append(f'#EXTINF:-1 tvg-id="{name}" tvg-name="{name}" '
                     f'tvg-logo="{it["logo"]}" group-title="{it["group"]}",{name}')
        lines.extend(it["opts"])   # 保留原源的 UA/Referer/DRM key，否则播不了
        lines.append(it["url"])
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"[完成] 已写入 {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
