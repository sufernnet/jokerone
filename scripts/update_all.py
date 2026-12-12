#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从指定直播源提取播放地址，写入 all.m3u 对应频道，输出 all-1.m3u。
运行完毕后输出表格形式的详细统计信息（成功、保留、跳过）。
新增：从 kulao 源提取 THRILL/catchplay 插入 MV 分组，提取 tvn 插入 HK 分组。
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from datetime import datetime, timedelta, timezone

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_URL = "https://raw.githubusercontent.com/sufernnet/jokerone/refs/heads/main/all.m3u"
OUTPUT_FILE = BASE_DIR / "all-1.m3u"

SOURCES = {
    "yang": "https://yang.sufern001.workers.dev/",
    "eric": "https://github.chenc.dev/raw.githubusercontent.com/CKL1211/eric/refs/heads/master/MyIPTV.m3u",
    "huashijie": "http://gc.gt.tc/c/huashijie.txt",
    "aptv": "https://caonima.898757.xyz/sub/Zz0uFf9Cz0kp/playlist.m3u?profile=aptv",
    "kulao": "https://kulao.sufern001.workers.dev/",
}

# 已有频道的更新目标（保持不变）
TARGETS = {
    "Now星影": ("huashijie", ["Now星影", "Now 星影", "Now星影台", "Now 爆谷星影台", "Now爆谷星影台", "NOW星影粤", "NOW星影"]),
    "Now爆谷": ("huashijie", ["Now爆谷", "Now 爆谷", "Now爆谷台", "Now 爆谷台", "NOW爆谷粤", "NOW爆谷"]),
    "美亚电影台": ("aptv", ["美亚电影台", "美亚电影", "美亞電影台", "美亞電影"]),
    "CHC动作电影": ("eric", ["CHC动作电影", "CHC動作電影", "CHC动作", "CHC動作"]),
    "CHC家庭影院": ("eric", ["CHC家庭影院", "CHC家庭"]),
    "CHC影迷电影": ("eric", ["CHC影迷电影", "CHC影迷"]),
    "BesTV4K电影": ("eric", ["BesTV4K电影", "BesTV4K電影", "BestTV4K电影", "BestTV4K電影"]),
    "南国都市": ("eric", ["南国都市", "南國都市", "南国都市4K", "南國都市4K"]),
    "動物星球": ("yang", ["動物星球", "动物星球", "Animal Planet", "AnimalPlanet"]),
    "Love Nature 4K": ("yang", ["Love Nature 4K", "Love Nature", "LoveNature", "Love Nature HD"]),
    "BesTV4K记录": ("eric", ["BesTV4K记录", "BesTV4K紀錄", "BestTV4K记录", "BestTV4K紀錄"]),
    "求索记录": ("eric", ["求索记录", "求索紀錄", "Discovery Science", "Discovery"]),
    "Now Sports 精選": ("yang", ["Now Sports 精選", "Now Sports精选", "Now Sports", "Now体育精选"]),
    "愛爾達體育1": ("yang", ["愛爾達體育1", "愛爾達體育1台", "爱尔达体育1", "爱尔达体育1台", "ELTA體育1"]),
    "愛爾達體育2": ("yang", ["愛爾達體育2", "愛爾達體育2台", "爱尔达体育2", "爱尔达体育2台", "ELTA體育2"]),
    "愛爾達體育3": ("yang", ["愛爾達體育3", "愛爾達體育3台", "爱尔达体育3", "爱尔达体育3台", "ELTA體育3"]),
    "愛爾達體育4": ("yang", ["愛爾達體育4", "愛爾達體育4台", "爱尔达体育4", "爱尔达体育4台", "ELTA體育4"]),
    "緯來體育": ("yang", ["緯來體育", "緯來體育台", "纬来体育", "纬来体育台", "VL Sports"]),
}

# 已有频道的分组映射（保持不变）
TARGET_GROUPS = {
    "Now星影": "MV", "Now爆谷": "MV", "美亚电影台": "MV",
    "CHC动作电影": "MV", "CHC家庭影院": "MV", "CHC影迷电影": "MV",
    "BesTV4K电影": "MV", "南国都市": "4K",
    "動物星球": "Discovery", "Love Nature 4K": "Discovery",
    "BesTV4K记录": "Discovery", "求索记录": "Discovery",
    "Now Sports 精選": "Sports", "愛爾達體育1": "Sports",
    "愛爾達體育2": "Sports", "愛爾達體育3": "Sports",
    "愛爾達體育4": "Sports", "緯來體育": "Sports",
}

# 新增频道配置：从 kulao 源提取，插入指定分组
NEW_CHANNELS = {
    "THRILL": {
        "source": "kulao",
        "aliases": ["THRILL", "Thrill", "thrill"],
        "group": "MV",
    },
    "catchplay": {
        "source": "kulao",
        "aliases": ["catchplay", "CatchPlay", "CATCHPLAY", "Catch Play"],
        "group": "MV",
    },
    "tvn": {
        "source": "kulao",
        "aliases": ["tvn", "tvN", "TVN", "TVn"],
        "group": "HK",
    },
}


def fetch_text(url: str, label: str) -> str:
    req = Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "*/*",
    })
    last_error = None
    for attempt in range(3):
        try:
            with urlopen(req, timeout=45) as response:
                raw = response.read()
            for encoding in ("utf-8-sig", "utf-8", "gb18030"):
                try:
                    return raw.decode(encoding)
                except UnicodeDecodeError:
                    continue
            return raw.decode("utf-8", errors="replace")
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"下载{label}失败：{last_error}")


def normalize(value: str) -> str:
    value = value.strip().casefold()
    value = re.sub(r"(hd|高清|标清|备用|超清|4k|8k|频道|台)", "", value, flags=re.I)
    return re.sub(r"[\s　_\-—·・:：,，.。()（）\[\]【】]+", "", value)


def valid_url(value: str) -> bool:
    value = value.strip()
    return value.startswith(("http://", "https://", "rtmp://", "rtsp://"))


def parse_extinf_playlist(content: str) -> dict[str, str]:
    result: dict[str, str] = {}
    lines = content.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    pending_names: list[str] = []

    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("#EXTINF"):
            pending_names = []
            if "," in s:
                pending_names.append(s.rsplit(",", 1)[1].strip().strip('"'))
            for attr in ("tvg-name", "tvg-id"):
                match = re.search(r'(?:^|\s)' + re.escape(attr) + r'="([^"]*)"', s, re.I)
                if match and match.group(1).strip():
                    pending_names.append(match.group(1).strip())
            continue
        if s.startswith("#"):
            continue
        if valid_url(s) and pending_names:
            for name in pending_names:
                key = normalize(name)
                if key and key not in result:
                    result[key] = s
            pending_names = []
        elif not s.startswith("#"):
            pending_names = []
    return result


def parse_text_playlist(content: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for raw_line in content.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        for separator in (",", "$", "|", "\t"):
            if separator in line:
                name, candidate = line.split(separator, 1)
                candidate = candidate.strip()
                if separator in candidate:
                    candidate = candidate.split(separator, 1)[0].strip()
                if valid_url(candidate):
                    result.setdefault(normalize(name.strip()), candidate)
                    break
    return result


def parse_source(content: str) -> dict[str, str]:
    result = parse_extinf_playlist(content)
    for key, value in parse_text_playlist(content).items():
        result.setdefault(key, value)
    return result


def find_source_url(source_index: dict[str, str], aliases: list[str]) -> str | None:
    for alias in aliases:
        key = normalize(alias)
        value = source_index.get(key)
        if value and valid_url(value):
            return value
            
    for alias in aliases:
        key = normalize(alias)
        for src_key, src_url in source_index.items():
            if key in src_key and valid_url(src_url):
                return src_url
    return None


def parse_group(extinf: str) -> str | None:
    match = re.search(r'group-title="([^"]*)"', extinf, re.I)
    return match.group(1).strip() if match else None


def replace_target_urls(original: str, source_indexes: dict[str, dict[str, str]], source_errors: dict[str, str]) -> tuple[str, dict, dict]:
    newline = "\r\n" if "\r\n" in original else "\n"
    lines = original.splitlines()
    updated: list[str] = []
    
    stats = {
        "changed": [],
        "same": [],
        "missing": [],
        "skipped_group": [],
        "new_added": [],   # 新增的频道
        "new_updated": [], # 新增频道中更新了地址的
    }

    # 用于跟踪哪些新频道已经被处理过（避免重复添加）
    handled_new = set()

    i = 0
    while i < len(lines):
        line = lines[i]
        updated.append(line)

        if line.startswith("#EXTINF"):
            display_name = line.split(",", 1)[1].strip() if "," in line else ""
            actual_group = parse_group(line)
            
            # 1. 处理已有 TARGETS 中的频道
            if display_name in TARGETS:
                expected_group = TARGET_GROUPS.get(display_name, "")
                if actual_group != expected_group:
                    stats["skipped_group"].append((display_name, actual_group, expected_group))
                else:
                    source_key, aliases = TARGETS[display_name]
                    if source_key in source_errors:
                        missing_reason = f"源 {source_key} 下载失败 ({source_errors[source_key]})"
                        new_url = None
                    else:
                        idx = source_indexes.get(source_key, {})
                        new_url = find_source_url(idx, aliases)
                        if not new_url:
                            missing_reason = f"在源 {source_key} 中未找到匹配别名"

                    j = i + 1
                    while j < len(lines) and (not lines[j].strip() or lines[j].lstrip().startswith("#")):
                        updated.append(lines[j])
                        j += 1

                    if j < len(lines):
                        old_url = lines[j].strip()
                        if new_url:
                            updated.append(new_url)
                            if old_url != new_url:
                                stats["changed"].append((display_name, old_url, new_url))
                            else:
                                stats["same"].append(display_name)
                        else:
                            updated.append(lines[j])
                            stats["missing"].append((display_name, missing_reason))
                        i = j + 1
                        continue
                    else:
                        stats["missing"].append((display_name, "原文件中缺少播放地址"))

            # 2. 处理 NEW_CHANNELS 中的频道（如果它们已经存在于文件中）
            elif display_name in NEW_CHANNELS:
                cfg = NEW_CHANNELS[display_name]
                expected_group = cfg["group"]
                if actual_group == expected_group:
                    source_key = cfg["source"]
                    aliases = cfg["aliases"]
                    if source_key in source_errors:
                        missing_reason = f"源 {source_key} 下载失败 ({source_errors[source_key]})"
                        new_url = None
                    else:
                        idx = source_indexes.get(source_key, {})
                        new_url = find_source_url(idx, aliases)
                        if not new_url:
                            missing_reason = f"在源 {source_key} 中未找到匹配别名"

                    j = i + 1
                    while j < len(lines) and (not lines[j].strip() or lines[j].lstrip().startswith("#")):
                        updated.append(lines[j])
                        j += 1

                    if j < len(lines):
                        old_url = lines[j].strip()
                        if new_url:
                            updated.append(new_url)
                            if old_url != new_url:
                                stats["new_updated"].append((display_name, old_url, new_url))
                            else:
                                stats["same"].append(display_name)
                        else:
                            updated.append(lines[j])
                            stats["missing"].append((display_name, missing_reason))
                        handled_new.add(display_name)
                        i = j + 1
                        continue
                else:
                    # 存在同名频道但分组不对，记录并跳过，让后面的逻辑决定是否要添加
                    pass

        i += 1

    result = newline.join(updated)
    if original.endswith(("\n", "\r")):
        result += newline

    # 3. 添加尚未存在的新频道
    for name, cfg in NEW_CHANNELS.items():
        if name in handled_new:
            continue
        source_key = cfg["source"]
        aliases = cfg["aliases"]
        group = cfg["group"]

        if source_key in source_errors:
            stats["missing"].append((f"[新增]{name}", f"源 {source_key} 下载失败"))
            continue

        idx = source_indexes.get(source_key, {})
        new_url = find_source_url(idx, aliases)
        if not new_url:
            stats["missing"].append((f"[新增]{name}", f"在源 {source_key} 中未找到匹配别名"))
            continue

        extinf = f'#EXTINF:-1 group-title="{group}",{name}'
        result = result.rstrip("\r\n") + newline + extinf + newline + new_url + newline
        stats["new_added"].append((name, group, new_url))

    return result, stats, handled_new


def print_table(headers: list[str], rows: list[tuple], max_col_widths: dict[int, int] = None):
    """打印整齐的终端表格"""
    if not rows:
        return
    
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            text = str(cell)
            calc_len = sum(2 if '\u4e00' <= char <= '\u9fff' else 1 for char in text)
            if max_col_widths and i in max_col_widths and calc_len > max_col_widths[i]:
                calc_len = max_col_widths[i]
            col_widths[i] = max(col_widths[i], calc_len)

    header_line = " | ".join(h.ljust(w) for h, w in zip(headers, col_widths))
    print(f"  {header_line}")
    print(f"  {'-' * len(header_line)}")
    
    for row in rows:
        row_cells = []
        for i, cell in enumerate(row):
            text = str(cell)
            if max_col_widths and i in max_col_widths and len(text) > max_col_widths[i]:
                text = text[:max_col_widths[i]-3] + "..."
            calc_len = sum(2 if '\u4e00' <= char <= '\u9fff' else 1 for char in text)
            padding = " " * (col_widths[i] - calc_len + 1)
            row_cells.append(text + padding)
        print(f"  {'|'.join(row_cells)}")


def main() -> int:
    print("=" * 80)
    print("开始生成 all-1.m3u")
    print("=" * 80)

    all_content = fetch_text(INPUT_URL, "all.m3u")

    if not all_content.lstrip().startswith("#EXTM3U"):
        all_content = "#EXTM3U\n" + all_content

    source_indexes: dict[str, dict[str, str]] = {}
    source_errors: dict[str, str] = {}
    
    print("【源站抓取状态】")
    for key, url in SOURCES.items():
        try:
            content = fetch_text(url, f"{key}直播源")
            source_indexes[key] = parse_source(content)
            print(f"  - {key:10s} : ✅ 成功，解析到 {len(source_indexes[key]):3d} 个频道")
        except Exception as e:
            err_msg = str(e).split("：", 1)[-1]
            print(f"  - {key:10s} : ❌ 失败！({err_msg})")
            source_errors[key] = err_msg
            source_indexes[key] = {}

    result, stats, _ = replace_target_urls(all_content, source_indexes, source_errors)

    has_channel = any(line.lstrip().startswith("#EXTINF") for line in result.splitlines())
    has_play_url = any(valid_url(line.strip()) for line in result.splitlines())
    if not result.strip() or not has_channel or not has_play_url:
        raise RuntimeError("生成结果校验失败：文件为空、没有频道记录或没有有效播放地址，取消写入。")

    beijing_tz = timezone(timedelta(hours=8))
    generated_at = datetime.now(beijing_tz).strftime("%Y-%m-%d %H:%M:%S.%f")
    newline = "\r\n" if "\r\n" in result else "\n"
    result = result.rstrip("\r\n") + newline + f"# Generated at (Beijing): {generated_at}" + newline

    OUTPUT_FILE.write_text(result, encoding="utf-8", newline="")

    print("\n" + "=" * 80)
    print("【替换结果详细统计】")
    print("=" * 80)
    
    # 1. 已有频道地址更新
    if stats["changed"]:
        print(f"\n✅ [已有频道地址更新] 共 {len(stats['changed'])} 个：")
        rows = []
        for name, old_u, new_u in stats["changed"]:
            rows.append((name, old_u, new_u))
        print_table(["频道名称", "旧地址", "新地址"], rows, max_col_widths={1: 45, 2: 45})
    else:
        print("\n✅ [已有频道地址更新] : 无")

    # 2. 地址无变化
    if stats["same"]:
        print(f"\n➖ [地址无变化] 共 {len(stats['same'])} 个：")
        print("  " + ", ".join(stats["same"]))

    # 3. 未获取到新地址
    if stats["missing"]:
        print(f"\n❌ [未获取到新地址，保留原地址] 共 {len(stats['missing'])} 个：")
        rows = []
        for name, reason in stats["missing"]:
            rows.append((name, reason))
        print_table(["频道名称", "原因"], rows)
        
    # 4. 分组不匹配
    if stats["skipped_group"]:
        print(f"\n⚠️ [分组不匹配，安全跳过] 共 {len(stats['skipped_group'])} 个：")
        rows = []
        for name, act, exp in stats["skipped_group"]:
            rows.append((name, str(act), str(exp)))
        print_table(["频道名称", "实际分组", "预期分组"], rows)

    # 5. 新增频道
    if stats["new_added"]:
        print(f"\n🆕 [新增插入频道] 共 {len(stats['new_added'])} 个：")
        rows = []
        for name, group, url in stats["new_added"]:
            rows.append((name, group, url))
        print_table(["频道名称", "分组", "地址"], rows, max_col_widths={2: 45})

    if stats["new_updated"]:
        print(f"\n🔄 [新增频道地址更新] 共 {len(stats['new_updated'])} 个：")
        rows = []
        for name, old_u, new_u in stats["new_updated"]:
            rows.append((name, old_u, new_u))
        print_table(["频道名称", "旧地址", "新地址"], rows, max_col_widths={1: 45, 2: 45})

    print("\n" + "=" * 80)
    print(f"最终文件输出：{OUTPUT_FILE.name}")
    print("=" * 80 + "\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR：{exc}", file=sys.stderr)
        raise SystemExit(1)
