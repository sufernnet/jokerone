#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从指定直播源提取播放地址，写入 all.m3u 对应频道，输出 all-1.m3u。
只替换目标频道的 URL 行；不改动 EXTINF、分组、Logo、频道顺序及其他频道。
每次运行必定覆盖生成新的 all-1.m3u。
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
    "aptv": "https://caonima.898757.xyz/sub/Zz0uFf9Cz0kp/playlist.m3u?profile=aptv",
}

# target display name -> (source key, source-side possible names)
TARGETS = {
    "Now星影": ("aptv", ["Now星影", "Now 星影", "Now星影台", "Now 爆谷星影台", "Now爆谷星影台"]),
    "Now爆谷": ("aptv", ["Now爆谷", "Now 爆谷", "Now爆谷台", "Now 爆谷台"]),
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

# 目标频道所在分组白名单，防止同名频道出现在其他分组时被误改。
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


def fetch_text(url: str, label: str) -> str:
    req = Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; JokerOne-IPTV-Updater/1.0)",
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
    # 忽略空格及常见标点差异，并去除常见的画质后缀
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
        if "," in line:
            name, candidate = line.split(",", 1)
            candidate = candidate.strip()
            if valid_url(candidate):
                result.setdefault(normalize(name.strip()), candidate)
                continue
        for separator in ("$", "|", "\t"):
            if separator in line:
                name, candidate = line.split(separator, 1)
                candidate = candidate.strip()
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
        value = source_index.get(normalize(alias))
        if value and valid_url(value):
            return value
    return None


def parse_group(extinf: str) -> str | None:
    match = re.search(r'group-title="([^"]*)"', extinf, re.I)
    return match.group(1).strip() if match else None


def replace_target_urls(original: str, source_indexes: dict[str, dict[str, str]]) -> tuple[str, list[str], list[str]]:
    newline = "\r\n" if "\r\n" in original else "\n"
    lines = original.splitlines()
    updated: list[str] = []
    changed: list[str] = []
    missing: list[str] = []

    i = 0
    while i < len(lines):
        line = lines[i]
        updated.append(line)

        if line.startswith("#EXTINF"):
            display_name = line.split(",", 1)[1].strip() if "," in line else ""
            if display_name in TARGETS and parse_group(line) == TARGET_GROUPS[display_name]:
                source_key, aliases = TARGETS[display_name]
                new_url = find_source_url(source_indexes[source_key], aliases)

                j = i + 1
                while j < len(lines) and (not lines[j].strip() or lines[j].lstrip().startswith("#")):
                    updated.append(lines[j])
                    j += 1

                if j < len(lines):
                    old_url = lines[j].strip()
                    if new_url:
                        updated.append(new_url)
                        if old_url != new_url:
                            changed.append(display_name)
                    else:
                        updated.append(lines[j])
                        missing.append(display_name)
                    i = j + 1
                    continue
                else:
                    missing.append(display_name)
        i += 1

    result = newline.join(updated)
    if original.endswith(("\n", "\r")):
        result += newline
    return result, changed, missing


def main() -> int:
    print("=" * 58)
    print("开始生成 all-1.m3u")
    print("=" * 58)

    all_content = fetch_text(INPUT_URL, "all.m3u")

    # 如果原文件没有 #EXTM3U 头，则手动补上，提高播放器兼容性
    if not all_content.lstrip().startswith("#EXTM3U"):
        all_content = "#EXTM3U\n" + all_content

    source_indexes: dict[str, dict[str, str]] = {}
    for key, url in SOURCES.items():
        try:
            content = fetch_text(url, f"{key}直播源")
            source_indexes[key] = parse_source(content)
            print(f"{key}：解析到 {len(source_indexes[key])} 个频道名称")
        except Exception as e:
            print(f"[警告] 获取源 {key} 失败：{e}")
            source_indexes[key] = {}

    result, changed, missing = replace_target_urls(all_content, source_indexes)

    has_channel = any(line.lstrip().startswith("#EXTINF") for line in result.splitlines())
    has_play_url = any(valid_url(line.strip()) for line in result.splitlines())
    if not result.strip() or not has_channel or not has_play_url:
        raise RuntimeError("生成结果校验失败：文件为空、没有频道记录或没有有效播放地址，取消写入。")

    # 每次运行写入不同的北京时间注释在文件末尾，确保内容一定发生变化，强制 GitHub 提交
    beijing_tz = timezone(timedelta(hours=8))
    generated_at = datetime.now(beijing_tz).strftime("%Y-%m-%d %H:%M:%S.%f")
    newline = "\r\n" if "\r\n" in result else "\n"
    # 确保原内容末尾没有多余的换行，然后再追加时间戳
    result = result.rstrip("\r\n") + newline + f"# Generated at (Beijing): {generated_at}" + newline

    # 写入文件（覆盖模式）
    OUTPUT_FILE.write_text(result, encoding="utf-8", newline="")

    print("-" * 58)
    print(f"输出文件：{OUTPUT_FILE.name}")
    print(f"成功替换：{len(changed)} 个频道")
    for name in changed:
        print(f"  [地址已更新] {name}")
    
    if missing:
        print(f"源中未找到新地址，保留 all.m3u 原地址：{len(missing)} 个")
        for name in missing:
            print(f"  [保留旧地址] {name}")
            
    print("=" * 58)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERROR：{exc}", file=sys.stderr)
        raise SystemExit(1)
