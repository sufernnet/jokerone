#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从指定直播源提取播放地址，写入 all.m3u 对应频道，输出 all-1.m3u。
运行完毕后输出表格形式的详细统计信息。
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

# 目标频道 -> (源键, 匹配别名列表)
TARGETS = {
    # --- kulao 源频道 ---
    "TVN": ("kulao", ["TVN", "tvN", "tvn", "TVn", "TVN高清"]),
    "catchplay电影台": ("kulao", ["catchplay", "CatchPlay", "catchplay电影", "catchplay电影台", "CATCHPLAY"]),
    "THRILL": ("kulao", ["THRILL", "Thrill", "thrill"]),
    # 兼容别名
    "catchplay": ("kulao", ["catchplay", "CatchPlay", "CATCHPLAY"]), 
    "tvn": ("kulao", ["tvn", "tvN", "TVN"]),           

    # --- 原有的源频道 ---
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

# 目标频道所在分组
TARGET_GROUPS = {
    "TVN": "HK", "catchplay电影台": "MV", "THRILL": "MV",
    "catchplay": "MV", "tvn": "HK",
    
    "Now星影": "MV", "Now爆谷": "MV", "美亚电影台": "MV",
    "CHC动作电影": "MV", "CHC家庭影院": "MV", "CHC影迷电影": "MV",
    "BesTV4K电影": "MV", "南国都市": "4K",
    "動物星球": "Discovery", "Love Nature 4K": "Discovery",
    "BesTV4K记录": "Discovery", "求索记录": "Discovery",
    "Now Sports 精選": "Sports", "愛爾達體育1": "Sports",
    "愛爾達體育2": "Sports", "愛爾達體育3": "Sports",
    "愛爾達體育4": "Sports", "緯來體育": "Sports",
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
        
        # 兼容逗号、美元符、竖线、制表符
        found = False
        for separator in (",", "$", "|", "\t"):
            if separator in line:
                name, candidate = line.split(separator, 1)
                candidate = candidate.strip()
                if separator in candidate:
                    candidate = candidate.split(separator, 1)[0].strip()
                if valid_url(candidate):
                    result.setdefault(normalize(name.strip()), candidate)
                    found = True
                    break
        if found:
            continue

        # 兼容空格分隔：比如 "TVN http://xxx"
        parts = line.split()
        if len(parts) >= 2 and valid_url(parts[-1]):
            name = " ".join(parts[:-1])
            result.setdefault(normalize(name.strip()), parts[-1])
            
    return result


def parse_source(content: str) -> dict[str, str]:
    result = parse_extinf_playlist(content)
    for key, value in parse_text_playlist(content).items():
        result.setdefault(key, value)
    return result


def find_source_url(source_index: dict[str, str], aliases: list[str]) -> str | None:
    # 1. 优先尝试精确匹配
    for alias in aliases:
        key = normalize(alias)
        value = source_index.get(key)
        if value and valid_url(value):
            return value
            
    # 2. 如果精确匹配不到，尝试模糊匹配
    for alias in aliases:
        key = normalize(alias)
        for src_key, src_url in source_index.items():
            if key in src_key and valid_url(src_url):
                return src_url
    return None


def parse_group(extinf: str) -> str | None:
    match = re.search(r'group-title="([^"]*)"', extinf, re.I)
    return match.group(1).strip() if match else None


def replace_target_urls(original: str, source_indexes: dict[str, dict[str, str]], source_errors: dict[str, str]) -> tuple[str, dict]:
    newline = "\r\n" if "\r\n" in original else "\n"
    lines = original.splitlines()
    updated: list[str] = []
    
    stats = {
        "changed": [],
        "same": [],
        "missing": [],
        "skipped_group": [],
        "appended": []
    }

    handled_names = set()

    i = 0
    while i < len(lines):
        line = lines[i]
        updated.append(line)

        if line.startswith("#EXTINF"):
            display_name = line.split(",", 1)[1].strip() if "," in line else ""
            
            if display_name in TARGETS:
                handled_names.add(display_name)
                actual_group = parse_group(line)
                expected_group = TARGET_GROUPS.get(display_name, "")
                
                # 【修复】忽略大小写和空格比较分组
                actual_g = actual_group.strip().casefold() if actual_group else ""
                expected_g = expected_group.strip().casefold()
                
                if actual_g != expected_g:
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
        i += 1

    result = newline.join(updated)
    if original.endswith(("\n", "\r")):
        result += newline

    # 【兜底】如果某些配置在 TARGETS 里的频道，原文件根本没有，则追加到末尾
    for name, cfg in TARGETS.items():
        if name in handled_names:
            continue
        source_key, aliases = cfg
        group = TARGET_GROUPS.get(name, "未分组")
        
        # 过滤掉为了兼容而加的别名
        if name in ["catchplay", "tvn"]: 
            continue 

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
        stats["appended"].append((name, group, new_url))

    return result, stats


def print_table(headers: list[str], rows: list[tuple], max_col_widths: dict[int, int] = None):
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

    # 【诊断】打印 kulao 源的部分频道名
    if "kulao" in source_indexes and source_indexes["kulao"]:
        sample = list(source_indexes["kulao"].keys())[:20]
        print("\n【kulao 源部分解析结果预览】")
        print(f"  {', '.join(sample)}")
        if len(source_indexes["kulao"]) > 20:
            print(f"  ...等共 {len(source_indexes['kulao'])} 个频道")

    result, stats = replace_target_urls(all_content, source_indexes, source_errors)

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
    
    if stats["changed"]:
        print(f"\n✅ [地址已更新] 共 {len(stats['changed'])} 个：")
        rows = [(n, o, nw) for n, o, nw in stats["changed"]]
        print_table(["频道名称", "旧地址", "新地址"], rows, max_col_widths={1: 45, 2: 45})
    else:
        print("\n✅ [地址已更新] : 无")

    if stats["same"]:
        print(f"\n➖ [地址无变化] 共 {len(stats['same'])} 个：")
        print("  " + ", ".join(stats["same"]))

    if stats["missing"]:
        print(f"\n❌ [未获取到新地址] 共 {len(stats['missing'])} 个：")
        rows = [(n, r) for n, r in stats["missing"]]
        print_table(["频道名称", "原因"], rows)
        
    if stats["skipped_group"]:
        print(f"\n⚠️ [分组不匹配，安全跳过] 共 {len(stats['skipped_group'])} 个：")
        rows = [(n, str(a), str(e)) for n, a, e in stats["skipped_group"]]
        print_table(["频道名称", "实际分组", "预期分组"], rows)

    if stats["appended"]:
        print(f"\n🆕 [自动追加频道] 共 {len(stats['appended'])} 个：")
        rows = [(n, g, u) for n, g, u in stats["appended"]]
        print_table(["频道名称", "所属分组", "地址"], rows, max_col_widths={2: 45})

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
