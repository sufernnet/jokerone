#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

# ===================== 路径 =====================

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SCRIPT_DIR)

SOURCE_URL = "https://yang.sufern001.workers.dev/"
OUTPUT_FILE = os.path.join(ROOT_DIR, "EE.m3u")
BB_FILE = os.path.join(ROOT_DIR, "BB.m3u")

HK_SOURCE_GROUP = "• Juli 「精選」"
TW_SOURCE_GROUP = "•台湾「限制」"

# ===================== ⭐ 港澳台精选（替换 HK） =====================

# HK新源
HK_NEW_SOURCE = "https://cdn.qd.je/live.m3u"
HK_GROUP_NAME = "HK"

# HK需要过滤掉的频道列表
HK_FILTER_LIST = [
    "CCTV1", "CCTV2", "CCTV3", "CCTV4", "CCTV5", "CCTV5+", "CCTV6", "CCTV7", "CCTV8",
    "CCTV9", "CCTV10", "CCTV11", "CCTV12", "CCTV13", "CCTV14", "CCTV15", "CCTV16", "CCTV17",
    "CCTV1港澳版", "澳视澳门", "澳视卫星", "澳门体育", "澳门综艺", "澳门莲花",
    "金光布袋戏", "民视影剧台", "公视戏剧", "采昌影剧台", "靖天映画", "靖天戏剧台",
    "靖天电影台", "靖洋戏剧台", "影迷数位电影台", "amc电影台", "CinemaWorld",
    "My Cinema Europe", "经典电影台", "CMusic", "DreamWorks梦工厂动画",
    "精选动漫台", "纬来电影台", "纬来戏剧台", "纬来体育台",
    "东森电影", "东森戏剧", "东森洋片", "咪咕4K(限移动网络)", "咪咕4K-2(限移动网络)",
    "广州综合", "广州新闻", "广州南国都市", "广东体育", "TVBJ1", "TVB1",
    "TVB星河", "广东珠江", "重温经典", "咪咕",
    "海峡卫视", "五星体育", "iQIYI", "天映经典", "黄金华剧台",
    "Now新聞台", "翡翠台", "八度空间"
]

# HK频道排序（按此顺序优先输出）
HK_TARGET_ORDER = [
    "凤凰中文", "凤凰资讯", "凤凰香港", "Now新聞台", "翡翠台", "翡翠一台", "TVB翡翠", "TVB翡翠(马来)", "TVB翡翠剧集台",
    "TVBJADE", "娱乐新闻", "无线新闻", "天映频道", "千禧经典", "明珠台",
    "TVB星河", "TVBPLUS", "TVBJ1", "TVB娱乐新闻", "TVB黄金华剧", "TVB功夫台", "TVB1",
    "HOY资讯", "HOYTV", "HOY77", "RTHK31", "RTHK32", "ROCK_Action", "MYTV黄金翡翠",
    "iQIYI", "Astro AEC", "Astro AOD", "Channel 5", "Channel 8", "Channel U",
    "ViuTVsix"
]

# ===================== TW 分组（从远程 URL 加载） =====================

# TW 数据源 URL
TW_SOURCE_URL = "https://raw.githubusercontent.com/sufernnet/jokerone/refs/heads/main/TW.m3u"

# TW 排序列表
TW_TARGET_ORDER = [
    "History 歷史頻道", "亞洲旅遊", "中天新聞台", "民視第一台", "民視台灣台", "民視",
    "華視", "寰宇新聞", "寰宇新聞台灣台", "寰宇財經", "三立綜合台", "ELTA娛樂", "靖天綜合",
    "鏡電視新聞台", "東森新聞", "華視新聞", "民視新聞", "三立iNEWS", "東森財經新聞", "中視新聞",
    "TVBS", "民視綜藝", "靖天育樂", "靖天國際台", "靖天歡樂台", "靖天資訊", "TVBS歡樂台", "韓國娛樂台",
    "ROCK Entertainment", "Lifetime 娛樂頻道", "電影原聲台CMusic", "TRACE Urban", "Mezzo Live HD",
    "INULTRA", "TRACE Sport Stars", "智林體育", "時尚運動X", "車迷 TV", "GINX Esports TV", "民視旅遊",
    "滾動力 Rollor", "TVBS新聞台", "un探索娛樂台", "ELTATW", "MagellanTV頻道", "民視影劇", "HITS頻道",
    "八大精彩", "FashionTV 時尚頻道", "CI 罪案偵查頻道", "視納華仁紀實頻道", "影迷數位紀實台",
    "采昌影劇", "靖天映畫", "靖天電影", "影迷數位電影台", "amc 電影台", "Cinema World",
    "My Cinema Europe HD 我的歐洲電影", "CNBC Asia 財經台", "經典電影台", "中視", "中視新聞", "華視新聞",
    "三立新聞iNEWS", "DayStar"
]

# ===================== EXTRA =====================

EXTRA_URLS = [
    "https://tzdr.com/iptv.txt",
    "https://live.kilvn.com/iptv.m3u",
    "https://cdn.jsdelivr.net/gh/Guovin/iptv-api@gd/output/result.m3u",
    "https://gh-proxy.com/raw.githubusercontent.com/vbskycn/iptv/refs/heads/master/tv/iptv4.m3u",
    "http://175.178.251.183:6689/live.m3u",
    "https://m3u.ibert.me/ycl_iptv.m3u",
    "https://codeberg.org/Jsnzkpg/Jsnzkpg/raw/Jsnzkpg/Jsnzkpg1.m3u",
    "https://2026.xymm.ccwu.cc",
    "https://github.chenc.dev/raw.githubusercontent.com/CKL1211/eric/refs/heads/master/MyIPTV.m3u",
    "https://iptv.catvod.com/list.php?token=e222e4d00c9d1945c3387a6c63b434577afbefd92f01f3fa39da76f154997133"
]

CCTV_TARGET = [
    "世界地理", "兵器科技", "怀旧剧场", "第一剧场",
    "女性时尚", "风云足球", "风云音乐", "央视台球"
]

MV_TARGET_ORDER = [
    ("CHC动作电影", ["CHC动作电影", "CHC动作电影台", "CHC动作", "动作电影", "CHC动作电影HD"]),
    ("CHC家庭影院", ["CHC家庭影院", "CHC家庭电影", "家庭影院", "CHC家庭影院HD"]),
    ("CHC影迷电影", ["CHC影迷电影", "CHC影迷", "影迷电影", "CHC影迷电影HD"]),
    ("ROCK Action", ["ROCK Action", "ROCK Action", "ROCK Action HD"]),
    ("ROCK Xstream", ["ROCK Xstream", "ROCK Xstream", "ROCK Xstream HD"]),
    ("ROCK Entertainment", ["ROCK Entertainment", "ROCK Entertainment", "ROCK Entertainment HD"]),
    ("HBO王牌", ["HBO王牌", "HBO", "HBO HD"]),
    ("Cinemax", ["Cinemax", "Cinemax HD"]),
    ("Cinemax精选", ["Cinemax精选", "Cinemax精选HD"]),
    ("龙华电影", ["龙华电影", "龙华电影HD"]),
    ("龙华经典", ["龙华经典", "龙华经典HD"]),
    ("龙华偶像", ["龙华偶像", "龙华偶像HD"]),
    ("龙华日韩", ["龙华日韩", "龙华日韩HD"]),
    ("北京IPTV4K", ["北京IPTV4K", "北京IPTV 4K"]),
    ("天映频道", ["天映频道", "天映"]),
    ("天映新加坡", ["天映新加坡", "天映新加坡频道"]),
    ("爱奇艺", ["爱奇艺", "iQIYI"]),
    ("TVB星河", ["TVB星河", "星河频道"]),
]

CHC_KEYWORDS = ["CHC动作电影", "CHC家庭影院", "CHC影迷电影"]
HBO_KEYWORDS = ["HBO王牌", "Cinemax", "Cinemax精选"]
LONGHUA_KEYWORDS = ["龙华电影", "龙华经典", "龙华偶像", "龙华日韩", "龙华戏剧", "龙华洋片", "龙华卡通"]

LOGO_MAP = {
    "CHC影迷电影": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/CHC影迷电影.png",
    "CHC家庭影院": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/CHC家庭影院.png",
    "CHC动作电影": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/CHC动作电影.png"
}

LONGHUA_LOGO_MAP = {
    "龙华电影": "https://iptv.yang-1989.xyz/logo/龍華電影台.webp",
    "龙华经典": "https://iptv.yang-1989.xyz/logo/龍華經典台.webp",
    "龙华偶像": "https://iptv.yang-1989.xyz/logo/龍華偶像台.webp",
    "龙华日韩": "https://iptv.yang-1989.xyz/logo/龍華日韓台.webp",
    "龙华戏剧": "https://iptv.yang-1989.xyz/logo/龍華戲劇台.webp",
    "龙华洋片": "https://iptv.yang-1989.xyz/logo/龍華洋片台.webp",
    "龙华卡通": "https://iptv.yang-1989.xyz/logo/龍華卡通台.webp",
}

HK_LOGO_MAP = {
    "凤凰中文": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/凤凰中文.png",
    "凤凰资讯": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/凤凰资讯.png",
    "凤凰香港": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/凤凰香港.png",
    "Now新聞台": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/NOW新闻.png",
    "翡翠台": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/翡翠.png",
    "娱乐新闻": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/娱乐新闻.png",
    "无线新闻": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/无线新闻.png",
    "天映频道": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/天映.png",
    "千禧经典": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/千禧经典.png",
    "明珠台": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/明珠.png",
    "HOY资讯": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/HOY78.png",
    "RTHK31": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/RTH31.png",
    "RTHK32": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/RTH32.png",
    "Astro AEC": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/Astro_AEC.png",
    "Astro AOD": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/Astro_AOD.png",
    "TVB Plus": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/TVBPLUS.png",
    "HOY TV": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/HOY77.png",
    "HOY国际财经台": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/HOY76.png",
    "ViuTV": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/VIUTV.png",
    "CH8": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/CH8.png",
    "CHU": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/Channel U.png",
    "ViuTVsix": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/ViuTVsix.png",
    "翡翠剧集台": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/TVB翡翠剧集台(TVBDRAMA).png",
}

HK_LOGO_OVERRIDE = {
    "RTHK31": "https://iptv.yang-1989.xyz/logo/RTHK31.webp",
    "RTHK32": "https://iptv.yang-1989.xyz/logo/RTHK32.webp",
    "RTHK33": "https://iptv.yang-1989.xyz/logo/RTHK33.webp",
    "Channel 5": "https://iptv.yang-1989.xyz/logo/Channel%205.webp",
    "Channel 8": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/Channel 8.png",
    "CH5": "https://iptv.yang-1989.xyz/logo/Channel%205.webp",
    "CH8": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/Channel 8.png",
    "天映新加坡": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/天映.png",
    "爱奇艺": "https://iptv.yang-1989.xyz/logo/iQIYI.webp",
    "TVB亚洲武侠": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/TVB功夫.png",
    "龙祥时代": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/龙祥时代.png",
    "Astro QJ": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/QJ.webp",
    "Astro欢喜台": "https://raw.githubusercontent.com/xiasufern/AA/main/icon/HUA.webp",
}

# ===================== 下载 =====================

_download_cache = {}

def download(url, retry=5):
    """下载远程 M3U；失败时输出 HTTP 状态和异常，便于在 Actions 日志中定位。"""
    if url in _download_cache:
        return _download_cache[url]

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/plain,application/vnd.apple.mpegurl,application/x-mpegURL,*/*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Connection": "close",
    }

    for attempt in range(1, retry + 1):
        try:
            response = requests.get(
                url,
                headers=headers,
                timeout=(15, 45),
                allow_redirects=True,
            )
            print(
                f"下载请求 [{attempt}/{retry}]：{url} "
                f"| HTTP {response.status_code} "
                f"| {len(response.content)} bytes"
            )
            response.raise_for_status()

            text = response.text.lstrip("\ufeff\r\n \t")
            # 兼容部分没有 #EXTM3U 文件头、但包含标准频道条目的 M3U。
            if "#EXTINF" in text and "http" in text:
                _download_cache[url] = text
                return text

            preview = response.text[:300].replace("\n", " ")
            print(f"⚠️ 下载内容不是有效 M3U：{url}")
            print(f"响应内容预览：{preview}")

        except requests.exceptions.RequestException as exc:
            print(f"⚠️ 下载失败 [{attempt}/{retry}]：{url}；原因：{exc}")
            if getattr(exc, "response", None) is not None:
                print(f"HTTP 状态码：{exc.response.status_code}")
                print(f"响应内容：{exc.response.text[:300]}")

        if attempt < retry:
            wait_seconds = min(2 * attempt, 10)
            print(f"{wait_seconds} 秒后重试...")
            time.sleep(wait_seconds)

    print(f"❌ 下载最终失败：{url}")
    return ""

# ===================== 工具 =====================

def clean_name(name):
    name = re.sub(r'[\(\[\{（【].*?[\)\]\}）】]', '', name)
    return name.strip()

def clean_suffix(name):
    return re.sub(r'「[^」]*」$', '', name).strip()

def replace_name_in_extinf(extinf, new_name):
    parts = extinf.rsplit(',', 1)
    if len(parts) == 2:
        return parts[0] + ',' + new_name
    return extinf

def parse_name(extinf):
    raw = extinf.split(",", 1)[-1]
    return clean_suffix(clean_name(raw))

def parse_group(extinf):
    m = re.search(r'group-title="([^"]*)"', extinf)
    return m.group(1) if m else ""

def parse_tvg_logo(extinf):
    m = re.search(r'tvg-logo="([^"]*)"', extinf)
    return m.group(1) if m else ""

def normalize_group(extinf, group):
    if not extinf:
        return f'#EXTINF:-1 group-title="{group}",未知'
    if 'group-title="' in extinf:
        result = re.sub(r'group-title="[^"]*"', f'group-title="{group}"', extinf)
    else:
        result = extinf.replace("#EXTINF:-1", f'#EXTINF:-1 group-title="{group}"')
    return result if result else extinf

def dedup(data):
    seen = set()
    out = []
    for n, e, u in data:
        if u not in seen:
            seen.add(u)
            out.append((n, e, u))
    return out

def set_tvg_logo(extinf, logo_url):
    if not logo_url:
        return extinf
    if 'tvg-logo="' in extinf:
        return re.sub(r'tvg-logo="[^"]*"', f'tvg-logo="{logo_url}"', extinf)
    else:
        if 'group-title="' in extinf:
            return extinf.replace('group-title="', f'tvg-logo="{logo_url}" group-title="', 1)
        else:
            return extinf.replace("#EXTINF:-1", f'#EXTINF:-1 tvg-logo="{logo_url}"')

# ===================== 解析 =====================

def parse_m3u(content):
    lines = content.splitlines()
    out = []
    ext = None
    for l in lines:
        l = l.strip()
        if l.startswith("#EXTINF"):
            ext = l
        elif l.startswith("http") and ext:
            name = parse_name(ext)
            out.append((name, ext, l))
            ext = None
    return out

# ===================== HK（新源） =====================

def load_hk():
    raw = download(HK_NEW_SOURCE)
    if not raw:
        print("⚠️ 无法下载HK新源")
        return [], []
    data = parse_m3u(raw)
    print(f"✓ 从HK新源获取到 {len(data)} 个频道")

    longhua_keywords = ["龙华电影", "龙华经典", "龙华偶像", "龙华日韩", "龙华戏剧", "龙华洋片", "龙华卡通"]
    remove_keywords = ["广州综合", "广州新闻", "广州南国都市", "广东体育", "TVBJ1", "TVB1",
                       "TVB星河", "广东珠江", "重温经典", "咪咕"]

    filtered = []
    longhua = []
    for n, e, u in data:
        # 明确跳过带有 cdn.qd.je/163189/now 链接的频道
        if "cdn.qd.je/163189/now" in u:
            continue
            
        if any(k in n for k in remove_keywords):
            continue
        if any(k in n for k in longhua_keywords):
            cleaned = clean_suffix(clean_name(n))
            new_extinf = replace_name_in_extinf(e, cleaned)
            longhua.append((cleaned, new_extinf, u))
            continue
        if any(f in n for f in HK_FILTER_LIST):
            continue
        cleaned = clean_suffix(clean_name(n))
        new_extinf = replace_name_in_extinf(e, cleaned)
        filtered.append((cleaned, new_extinf, u))

    print(f"✓ 过滤后剩余 {len(filtered)} 个频道，龙华提取 {len(longhua)} 个")

    for i, (name, extinf, url) in enumerate(filtered):
        logo_url = None
        if name in HK_LOGO_MAP:
            logo_url = HK_LOGO_MAP[name]
        else:
            for key in HK_LOGO_MAP:
                if key in name or name in key:
                    logo_url = HK_LOGO_MAP[key]
                    break
        if logo_url:
            extinf = set_tvg_logo(extinf, logo_url)
            filtered[i] = (name, extinf, url)

    temp_dict = {n: (n, e, u) for n, e, u in filtered}
    result = []
    used = set()
    for target in HK_TARGET_ORDER:
        for name in temp_dict.keys():
            if target in name or name in target:
                if name not in used:
                    result.append(temp_dict[name])
                    used.add(name)
                break
    for name in temp_dict.keys():
        if name not in used:
            result.append(temp_dict[name])

    longhua.sort(key=lambda x: x[0])
    return result, longhua

# ===================== TW（从远程 URL 加载） =====================

def load_tw_from_url():
    raw = download(TW_SOURCE_URL)
    if not raw:
        print("⚠️ 无法下载TW数据源")
        return []
    data = parse_m3u(raw)
    print(f"✓ 从TW数据源获取到 {len(data)} 个频道")
    seen_urls = set()
    unique_data = []
    for n, e, u in data:
        if u not in seen_urls:
            seen_urls.add(u)
            unique_data.append((n, e, u))
    temp_dict = {n: (n, e, u) for n, e, u in unique_data}
    result = []
    used = set()
    for target in TW_TARGET_ORDER:
        for name in temp_dict.keys():
            if name == target or target in name or name in target:
                if name not in used:
                    result.append(temp_dict[name])
                    used.add(name)
                break
    for name in temp_dict.keys():
        if name not in used:
            result.append(temp_dict[name])
    print(f"✓ TW频道排序完成，共 {len(result)} 个")
    return result

# ===================== MV =====================

def load_mv(mv_parsed=None):
    print("开始加载MV频道...")
    main_source = "https://raw.githubusercontent.com/CKL1211/eric/refs/heads/master/MyIPTV.m3u"

    if mv_parsed is not None:
        all_data = mv_parsed
        print(f"✓ 复用已下载的MV源数据，共 {len(all_data)} 个频道")
    else:
        raw_main = download(main_source)
        if not raw_main:
            print("⚠️ 无法下载主要MV源，尝试其他备选源...")
            all_data = []
            backup = [
                "https://github.chenc.dev/raw.githubusercontent.com/CKL1211/eric/refs/heads/master/MyIPTV.m3u",
                "https://raw.githubusercontent.com/vbskycn/iptv/refs/heads/master/tv/iptv4.m3u",
                "https://live.kilvn.com/iptv.m3u",
            ]
            for src in backup:
                raw = download(src)
                if raw:
                    all_data.extend(parse_m3u(raw))
                    print(f"✓ 从备选源获取到数据: {src}")
                    break
        else:
            all_data = parse_m3u(raw_main)
            print(f"✓ 从主源获取到 {len(all_data)} 个频道")

    if not all_data:
        print("❌ 所有源都无法获取数据")
        return []
    
    temp = []
    for n, e, u in all_data:
        group = parse_group(e)
        cond1 = any(k in group for k in ["综合", "电影", "影视", "MV", "娱乐", "影視"]) or \
                any(k in n for k in ["CHC", "龙华", "ROCK", "HBO", "Cinemax", "动作电影", "家庭影院", "影迷电影"])
        cond2 = (group == "北京" and any(k in n for k in ["北京IPTV4K", "4K"]))
        cond3 = (group == "港澳台" and any(k in n for k in ["天映频道", "天映新加坡", "爱奇艺", "TVB星河", "天映", "iQIYI", "星河"]))
        if cond1 or cond2 or cond3:
            cleaned = clean_suffix(clean_name(n))
            temp.append((cleaned, e, u))
    temp = dedup(temp)
    result = []
    for target_name, keywords in MV_TARGET_ORDER:
        candidates = []
        for n, e, u in temp:
            if any(kw.lower() in n.lower() for kw in keywords):
                candidates.append((n, e, u))
        if candidates:
            unique_candidates = []
            seen_urls = set()
            for n, e, u in candidates:
                if u not in seen_urls:
                    seen_urls.add(u)
                    unique_candidates.append((n, e, u))
            urls = [u for _, _, u in unique_candidates]
            best_url = pick_best(urls)
            for n, e, u in unique_candidates:
                if u == best_url:
                    ext = e
                    if n in LOGO_MAP:
                        ext = set_tvg_logo(ext, LOGO_MAP[n])
                    result.append((target_name, ext, u))
                    break
        else:
            print(f"✗ 未找到MV频道: {target_name}")

    chc_list = [x for x in result if any(k in x[0] for k in CHC_KEYWORDS)]
    hbo_list = [x for x in result if any(k in x[0] for k in HBO_KEYWORDS)]
    other_list = [x for x in result if not any(k in x[0] for k in CHC_KEYWORDS + HBO_KEYWORDS + LONGHUA_KEYWORDS)]
    longhua_list = [x for x in result if any(k in x[0] for k in LONGHUA_KEYWORDS)]

    result = chc_list + hbo_list + other_list + longhua_list
    print(f"MV频道加载完成，共 {len(result)} 个")
    return result

# ===================== 测速 =====================

def check(url):
    try:
        t0 = time.time()
        r = requests.get(url, timeout=5, stream=True)
        if r.status_code == 200:
            return url, time.time() - t0
    except:
        pass
    return url, 999

def pick_best(urls):
    if not urls:
        return None
    best = None
    best_t = 999
    with ThreadPoolExecutor(max_workers=5) as ex:
        for f in as_completed([ex.submit(check, u) for u in urls]):
            u, t = f.result()
            if t < best_t:
                best, best_t = u, t
    return best

# ===================== Discovery =====================

def load_discovery(data):
    discovery_channels = []
    groups_keywords = {
        "•綜合「Relay」": ["BBC Earth", "Discovery"],
        "•台灣「Relay」": ["動物星球"]
    }
    for group_name, keywords in groups_keywords.items():
        for n, e, u in data:
            if parse_group(e) != group_name:
                continue
            for kw in keywords:
                if kw.lower() in n.lower():
                    cleaned = clean_suffix(clean_name(n))
                    new_extinf = replace_name_in_extinf(e, cleaned)
                    discovery_channels.append((cleaned, new_extinf, u))
                    break
    discovery_channels = dedup(discovery_channels)
    print(f"✓ Discovery 分组提取到 {len(discovery_channels)} 个频道")
    return discovery_channels

# ===================== Sports =====================

def load_sports(data):
    sports_channels = []
    specific_rules = [
        ("•香港「Relay」", ["Now Sports 精選", "Now Sports 英超 2台"]),
        ("•台灣「Relay」", ["緯來體育"])
    ]
    for group_name, keywords in specific_rules:
        for n, e, u in data:
            if parse_group(e) != group_name:
                continue
            for kw in keywords:
                if kw.lower() in n.lower():
                    cleaned = clean_suffix(clean_name(n))
                    new_extinf = replace_name_in_extinf(e, cleaned)
                    sports_channels.append((cleaned, new_extinf, u))
                    break
    for n, e, u in data:
        if parse_group(e) == "•體育「Relay」":
            cleaned = clean_suffix(clean_name(n))
            new_extinf = replace_name_in_extinf(e, cleaned)
            sports_channels.append((cleaned, new_extinf, u))
    sports_channels = dedup(sports_channels)
    print(f"✓ Sports 分组提取到 {len(sports_channels)} 个频道")
    return sports_channels

# ===================== 主程序 =====================

def main():
    print("=" * 50)
    print("开始生成EE.m3u...")
    print("=" * 50)

    content = download(SOURCE_URL)
    if not content:
        raise RuntimeError(f"无法下载主源文件：{SOURCE_URL}；已重试多次，停止生成EE.m3u")

    all_data = parse_m3u(content)
    if not all_data:
        raise RuntimeError("源文件解析结果为空，停止生成EE.m3u")
    print(f"✓ 从源文件解析到 {len(all_data)} 个频道条目")

    mv_url = "https://raw.githubusercontent.com/CKL1211/eric/refs/heads/master/MyIPTV.m3u"
    print("正在下载 MV 主源（统一一次下载，原始GitHub地址）...")
    mv_raw = download(mv_url)
    print(f"MV raw 长度: {len(mv_raw)}")
    if len(mv_raw) > 0:
        print(f"MV raw 前100字符: {mv_raw[:100]}")
    
    mv_parsed = parse_m3u(mv_raw) if mv_raw else []
    if mv_parsed:
        print(f"✓ MV 主源解析到 {len(mv_parsed)} 个频道")
    else:
        print("⚠️ MV 主源下载失败或解析为空")

    print("正在从 SOURCE_URL 提取特定频道...")
    name_to_info = {}
    for n, e, u in all_data:
        cleaned = clean_suffix(clean_name(n))
        logo = parse_tvg_logo(e)
        if cleaned not in name_to_info:
            name_to_info[cleaned] = (e, u, logo)

    hk_relay_channels = []
    hk_relay_targets = ["Now新聞台", "翡翠台"]
    for target in hk_relay_targets:
        for n, e, u in all_data:
            if parse_group(e) == "•香港「Relay」" and target in n:
                cleaned = clean_suffix(clean_name(n))
                new_extinf = replace_name_in_extinf(e, cleaned)
                if cleaned in name_to_info and name_to_info[cleaned][2]:
                    logo = name_to_info[cleaned][2]
                    if 'tvg-logo="' not in new_extinf:
                        new_extinf = set_tvg_logo(new_extinf, logo)
                hk_relay_channels.append((cleaned, new_extinf, u))
                print(f"✓ 成功从香港Relay提取: {cleaned}")
                break
        else:
            print(f"⚠️ 未从香港Relay找到: {target}")

    popc_channel = None
    for n, e, u in all_data:
        if parse_group(e) == "•香港「Relay」" and "PopC" in n:
            cleaned = clean_suffix(clean_name(n))
            new_extinf = replace_name_in_extinf(e, cleaned)
            if cleaned in name_to_info and name_to_info[cleaned][2]:
                logo = name_to_info[cleaned][2]
                if 'tvg-logo="' not in new_extinf:
                    new_extinf = set_tvg_logo(new_extinf, logo)
            popc_channel = (cleaned, new_extinf, u)
            break

    viutvsix_channel = None
    for n, e, u in all_data:
        if parse_group(e) == "•香港「Relay」" and "ViuTVsix" in n:
            cleaned = clean_suffix(clean_name(n))
            new_extinf = replace_name_in_extinf(e, cleaned)
            if cleaned in name_to_info and name_to_info[cleaned][2]:
                logo = name_to_info[cleaned][2]
                if 'tvg-logo="' not in new_extinf:
                    new_extinf = set_tvg_logo(new_extinf, logo)
            viutvsix_channel = (cleaned, new_extinf, u)
            break

    now_sports_channel = None
    for n, e, u in all_data:
        if parse_group(e) == "•香港「Relay」" and "Now Sports 英超" in n:
            cleaned = clean_suffix(clean_name(n))
            new_extinf = replace_name_in_extinf(e, cleaned)
            if cleaned in name_to_info and name_to_info[cleaned][2]:
                logo = name_to_info[cleaned][2]
                if 'tvg-logo="' not in new_extinf:
                    new_extinf = set_tvg_logo(new_extinf, logo)
            now_sports_channel = (cleaned, new_extinf, u)
            break

    # 1、Love Nature 改为从 SOURCE_URL 的 •香港「Relay」 分组提取
    love_nature_channel = None
    for n, e, u in all_data:
        if parse_group(e) == "•香港「Relay」" and "Love Nature" in n:
            cleaned = clean_suffix(clean_name(n))
            new_extinf = replace_name_in_extinf(e, cleaned)
            if cleaned in name_to_info and name_to_info[cleaned][2]:
                logo = name_to_info[cleaned][2]
                if 'tvg-logo="' not in new_extinf:
                    new_extinf = set_tvg_logo(new_extinf, logo)
            love_nature_channel = (cleaned, new_extinf, u)
            print(f"✓ 成功从香港Relay提取: {cleaned}")
            break
    if not love_nature_channel:
        print("⚠️ 未从香港Relay找到: Love Nature")

    elta_channels = []
    elta_names = ["愛爾達體育 一", "愛爾達體育 二", "愛爾達體育 三", "愛爾達體育 四"]
    for target in elta_names:
        for n, e, u in all_data:
            if parse_group(e) == "•台灣「Relay」" and target in n:
                cleaned = clean_suffix(clean_name(n))
                new_extinf = replace_name_in_extinf(e, cleaned)
                if cleaned in name_to_info and name_to_info[cleaned][2]:
                    logo = name_to_info[cleaned][2]
                    if 'tvg-logo="' not in new_extinf:
                        new_extinf = set_tvg_logo(new_extinf, logo)
                elta_channels.append((cleaned, new_extinf, u))
                break

    print("正在加载HK频道...")
    hk, longhua = load_hk()
    if viutvsix_channel:
        hk.append(viutvsix_channel)
        hk = dedup(hk)
    if hk_relay_channels:
        hk.extend(hk_relay_channels)
        hk = dedup(hk)
        
    temp_dict = {n: (n, e, u) for n, e, u in hk}
    hk_sorted = []
    used = set()
    for target in HK_TARGET_ORDER:
        for name in temp_dict.keys():
            if target in name or name in target:
                if name not in used:
                    hk_sorted.append(temp_dict[name])
                    used.add(name)
                break
    for name in temp_dict.keys():
        if name not in used:
            hk_sorted.append(temp_dict[name])
    hk = hk_sorted

    for i, (name, extinf, url) in enumerate(hk):
        logo_url = None
        if name in HK_LOGO_OVERRIDE:
            logo_url = HK_LOGO_OVERRIDE[name]
        else:
            for key in HK_LOGO_OVERRIDE:
                if key in name or name in key:
                    logo_url = HK_LOGO_OVERRIDE[key]
                    break
        if logo_url:
            extinf = set_tvg_logo(extinf, logo_url)
            hk[i] = (name, extinf, url)

    hk = [item for item in hk if "爱奇艺" not in item[0] and "iQIYI" not in item[0]]
    hk_new = []
    for name, extinf, url in hk:
        if "TVB亚洲武侠" in name or "TVB亚洲武俠" in name:
            if 'tvg-name="' in extinf:
                extinf = re.sub(r'tvg-name="[^"]*"', 'tvg-name="TVB 功夫台"', extinf)
            else:
                extinf = extinf.replace("#EXTINF:-1", '#EXTINF:-1 tvg-name="TVB 功夫台"', 1)
        hk_new.append((name, extinf, url))
    hk = hk_new
    print(f"HK频道加载完成，共 {len(hk)} 个，龙华系列 {len(longhua)} 个")

    print("正在加载TW频道...")
    tw = load_tw_from_url()
    # 去掉 TW 分组里面的 Love Nature 频道
    tw = [item for item in tw if "Love Nature" not in item[0]]
    print(f"TW频道加载完成，共 {len(tw)} 个")

    print("正在加载MV频道...")
    mv = load_mv(mv_parsed)
    if popc_channel:
        mv.append(popc_channel)
        mv = dedup(mv)

    for i, (name, extinf, url) in enumerate(longhua):
        logo_url = None
        for key in LONGHUA_LOGO_MAP:
            if key in name or name in key:
                logo_url = LONGHUA_LOGO_MAP[key]
                break
        if logo_url:
            extinf = set_tvg_logo(extinf, logo_url)
            longhua[i] = (name, extinf, url)
    mv.extend(longhua)
    mv = dedup(mv)

    non_longhua = [x for x in mv if not any(k in x[0] for k in LONGHUA_KEYWORDS)]
    longhua_only = [x for x in mv if any(k in x[0] for k in LONGHUA_KEYWORDS)]
    mv = non_longhua + longhua_only

    print("正在加载 Discovery 分组...")
    discovery = load_discovery(all_data)
    # 1、Love Nature 从 •香港「Relay」 提取后加入 Discovery 分组
    if love_nature_channel:
        discovery.append(love_nature_channel)
    tw_move_keywords = ["History 歷史頻道", "亞洲旅遊"]
    tw_moved = []
    tw_remain = []
    for item in tw:
        if any(kw.lower() in item[0].lower() for kw in tw_move_keywords):
            tw_moved.append(item)
        else:
            tw_remain.append(item)
    tw = tw_remain
    discovery.extend(tw_moved)
    discovery = dedup(discovery)

    print("正在加载 Sports 分组...")
    sports = load_sports(all_data)
    if now_sports_channel:
        sports.append(now_sports_channel)
    for ch in elta_channels:
        sports.append(ch)
    sports = dedup(sports)

    def extract_by_group_and_name(m3u_data, group_name, name_keywords):
        results = []
        for n, e, u in m3u_data:
            if parse_group(e) == group_name:
                for kw in name_keywords:
                    if kw.lower() in n.lower():
                        cleaned = clean_suffix(clean_name(n))
                        new_extinf = replace_name_in_extinf(e, cleaned)
                        results.append((cleaned, new_extinf, u))
                        break
        return results

    guangdong_sports = extract_by_group_and_name(mv_parsed, "廣東台", ["广东体育"])
    guangdong_channel = guangdong_sports[0] if guangdong_sports else None

    fourk_names = ["北京IPTV4K", "爱上4K", "广东4K超高清", "南国都市4K"]
    fourk_channels = []
    for name in fourk_names:
        chs = extract_by_group_and_name(mv_parsed, "4K台", [name])
        if chs:
            fourk_channels.append(chs[0])

    bestv_movie = extract_by_group_and_name(mv_parsed, "4K台", ["BesTV4K电影"])
    bestv_doc = extract_by_group_and_name(mv_parsed, "4K台", ["BesTV4K记录"])
    qiusuo_doc = extract_by_group_and_name(mv_parsed, "數字台", ["求索记录"])

    cctv4k = None
    for n, e, u in all_data:
        if "CCTV4K" in n:
            cleaned = clean_suffix(clean_name(n))
            new_extinf = replace_name_in_extinf(e, cleaned)
            cctv4k = (cleaned, new_extinf, u)
            break

    fourk_list = []
    if cctv4k:
        fourk_list.append(cctv4k)
    fourk_list.extend(fourk_channels)

    move_to_mv = []
    for item in fourk_list[:]:
        if "北京IPTV4K" in item[0] or "爱上4K" in item[0]:
            move_to_mv.append(item)
            fourk_list.remove(item)
    if move_to_mv:
        chc_indices = [i for i, (n, e, u) in enumerate(mv) if any(k in n for k in CHC_KEYWORDS)]
        if chc_indices:
            insert_pos = max(chc_indices) + 1
            for ch in reversed(move_to_mv):
                mv.insert(insert_pos, ch)
        else:
            mv.extend(move_to_mv)
        mv = dedup(mv)

    tao_movie = extract_by_group_and_name(mv_parsed, "北上台", ["北京IPTV淘电影"])
    if tao_movie:
        bj_4k_index = -1
        for i, (n, e, u) in enumerate(mv):
            if "北京IPTV4K" in n:
                bj_4k_index = i
                break
        if bj_4k_index != -1:
            mv.insert(bj_4k_index + 1, tao_movie[0])
        else:
            mv.append(tao_movie[0])
        mv = dedup(mv)

    if bestv_movie:
        hbo_indices = [i for i, (n, e, u) in enumerate(mv) if any(k in n for k in HBO_KEYWORDS)]
        if hbo_indices:
            insert_pos = max(hbo_indices) + 1
            mv.insert(insert_pos, bestv_movie[0])
        else:
            mv.append(bestv_movie[0])
        mv = dedup(mv)

    if bestv_doc:
        discovery.append(bestv_doc[0])
    if qiusuo_doc:
        discovery.append(qiusuo_doc[0])

    wxty = extract_by_group_and_name(mv_parsed, "數字台", ["五星体育"])
    if wxty:
        sports.append(wxty[0])

    # 2、五星体育频道播放链接直接用 https://cdn.qd.je/163189/wxty
    wxty_url = "http://198.204.228.26/live/wxtyhd.m3u8?ysp"
    wxty_extinf = (
        '#EXTINF:-1 tvg-id="五星体育" tvg-name="五星体育" '
        'tvg-logo="https://raw.githubusercontent.com/xiasufern/AA/main/icon/五星体育.png" '
        'group-title="Sports",五星体育'
    )
    wxty_entry = ("五星体育", wxty_extinf, wxty_url)

    # 用新链接替换掉从 mv_parsed 提取的五星体育
    sports = [item for item in sports if "五星体育" not in item[0]]
    sports.append(wxty_entry)

    jbty_extinf = '#EXTINF:-1 tvg-id="劲爆体育" tvg-name="劲爆体育" tvg-logo="https://raw.githubusercontent.com/xiasufern/AA/main/icon/劲爆体育.png" group-title="Sports",劲爆体育'
    jbty_url = "http://221.7.49.226:50085/tsfile/live/0017_3.m3u8?key=txiptv&playlive=1&authid=0"
    jbty_entry = ("劲爆体育", jbty_extinf, jbty_url)
    sports.append(jbty_entry)

    if guangdong_channel:
        index = -1
        for i, (n, e, u) in enumerate(sports):
            if "五星体育" in n:
                index = i
                break
        if index != -1:
            sports.insert(index + 1, guangdong_channel)
        else:
            sports.append(guangdong_channel)

    print("正在提取 HBO 频道...")
    hbo_list = []
    hbo_groups = ["•綜合「Relay」", "•台灣「Relay」"]
    hbo_filter = ["HBO Hits", "HBO Family", "HBO Signature"]
    for n, e, u in all_data:
        group = parse_group(e)
        if group not in hbo_groups:
            continue
        if "hbo" in n.lower():
            if any(f.lower() in n.lower() for f in hbo_filter):
                continue
            cleaned = clean_suffix(clean_name(n))
            new_extinf = replace_name_in_extinf(e, cleaned)
            if cleaned in name_to_info and name_to_info[cleaned][2]:
                logo = name_to_info[cleaned][2]
                if 'tvg-logo="' not in new_extinf:
                    new_extinf = set_tvg_logo(new_extinf, logo)
            hbo_list.append((cleaned, new_extinf, u))
    hbo_list = dedup(hbo_list)
    if hbo_list:
        hbo_indices = [i for i, (n, e, u) in enumerate(mv) if any(k in n for k in HBO_KEYWORDS)]
        if hbo_indices:
            insert_pos = max(hbo_indices) + 1
            for ch in reversed(hbo_list):
                mv.insert(insert_pos, ch)
        else:
            mv.extend(hbo_list)
        mv = dedup(mv)

    non_longhua = [x for x in mv if not any(k in x[0] for k in LONGHUA_KEYWORDS)]
    longhua_only = [x for x in mv if any(k in x[0] for k in LONGHUA_KEYWORDS)]
    mv = non_longhua + longhua_only

    cctv16_extinf = '#EXTINF:-1 tvg-id="CCTV16" tvg-name="CCTV16" tvg-logo="https://raw.githubusercontent.com/xiasufern/AA/main/icon/CCTV16.png" group-title="Sports",CCTV16'
    cctv16_url = "http://192.168.100.1:8767/cctv164k.m3u8"
    cctv16_entry = ("CCTV16", cctv16_extinf, cctv16_url)
    sports.append(cctv16_entry)
    sports = dedup(sports)

    def sports_sort_key(item):
        name = item[0]
        order = [
            "五星体育", "劲爆体育", "广东体育", "CCTV16", "Apple TV", "Now Sports", "愛爾達體育",
            "緯來體育", "Eurosport"
        ]
        for idx, keyword in enumerate(order):
            if keyword.lower() in name.lower():
                return idx
        return len(order)

    sports.sort(key=sports_sort_key)

    out = '#EXTM3U x-tvg-url="https://epg.zsdc.eu.org/t.xml.gz"\n\n'

    try:
        with open(BB_FILE, encoding="utf-8") as f:
            for l in f:
                if not l.startswith("#EXTM3U"):
                    out += l
    except Exception as e:
        print(f"⚠️ 无法读取 BB.m3u: {e}")

    lines_out = out.splitlines()
    cleaned_lines = []
    prev_empty = False
    for line in lines_out:
        is_empty = line.strip() == ""
        if is_empty and prev_empty:
            continue
        cleaned_lines.append(line)
        prev_empty = is_empty
    out = "\n".join(cleaned_lines)

    hk = [item for item in hk if not any(k in item[0] for k in ["龙祥时代", "Astro QJ"])]

    phoenix_overrides = {
        "凤凰中文": (
            "凤凰中文",
            '#EXTINF:-1 tvg-name="凤凰中文" tvg-logo="https://raw.githubusercontent.com/xiasufern/AA/main/icon/凤凰中文.png" group-title="HK",凤凰中文',
            #"http://101.68.56.165:8188/rtp/233.50.202.35:5140"
            #"http://z2m.eversouthhangzhou.com.cn:8188/rtp/233.50.202.35:5140"
            "http://www.ct123.online:8188/rtp/239.69.2.20:11274"
        ),
        "凤凰资讯": (
            "凤凰资讯",
            '#EXTINF:-1 tvg-name="凤凰资讯" tvg-logo="https://raw.githubusercontent.com/xiasufern/AA/main/icon/凤凰资讯.png" group-title="HK",凤凰资讯',
            #"http://101.68.56.165:8188/rtp/233.50.202.36:5140"
            #"http://z2m.eversouthhangzhou.com.cn:8188/rtp/233.50.202.36:5140"
            "http://www.ct123.online:8188/rtp/239.69.2.19:11268"
        ),
        "凤凰香港": (
            "凤凰香港",
            '#EXTINF:-1 tvg-name="凤凰香港" tvg-logo="https://raw.githubusercontent.com/xiasufern/AA/main/icon/凤凰香港.png" group-title="HK",凤凰香港',
            #"http://bobohome.ignorelist.com:20247/fengshows?id=3.m3u8"
            "https://hrtv.118138.xyz/hr/5Yek5Yew6aaZ5riv.m3u8"
        )
    }

    hk = [item for item in hk if not any(k in item[0] for k in phoenix_overrides)]
    # 移除原有 Now 新聞台条目，统一使用指定的新播放地址
    hk = [item for item in hk if not any(k in item[0] for k in ["Now新聞台", "Now新闻台", "NOW新闻台"])]
    now_hk_entry = (
        "NOW新闻台",
        '#EXTINF:-1 tvg-name="Now新聞台" group-title="HK",NOW新闻台',
        "http://cdn5.163189.xyz/163189/now"
    )
    hk = [phoenix_overrides[k] for k in ["凤凰中文", "凤凰资讯", "凤凰香港"]] + [now_hk_entry] + hk

    # Sports 分组不保留 F1 频道
    sports = [item for item in sports if "F1" not in item[0]]

    def append_group(group_name, data):
        nonlocal out
        if data:
            # HK分组不额外输出“# HK”注释行，只保留EXTINF中的group-title="HK"
            if group_name != "HK":
                if out.rstrip().endswith("\n"):
                    out += f"# {group_name}\n"
                else:
                    out += f"\n# {group_name}\n"
            for n, e, u in data:
                out += normalize_group(e, group_name) + "\n" + u + "\n"
            out = out.rstrip() + "\n"

    append_group("MV", mv)
    append_group("HK", hk)
    append_group("TW", tw)
    append_group("Discovery", discovery)
    append_group("Sports", sports)
    append_group("4K", fourk_list)

    final_lines = out.splitlines()
    final_cleaned = []
    prev_empty = False
    for line in final_lines:
        is_empty = line.strip() == ""
        if is_empty and prev_empty:
            continue
        final_cleaned.append(line)
        prev_empty = is_empty
    out = "\n".join(final_cleaned)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(out)

    print("=" * 50)
    print("✅ 完成！")
    print(f"输出文件: {OUTPUT_FILE}")
    print(f"HK频道数: {len(hk)}")
    print(f"TW频道数: {len(tw)}")
    print(f"MV频道数: {len(mv)}")
    print(f"Discovery频道数: {len(discovery)}")
    print(f"Sports频道数: {len(sports)}")
    print(f"4K频道数: {len(fourk_list)}")
    print("=" * 50)

if __name__ == "__main__":
    main()
