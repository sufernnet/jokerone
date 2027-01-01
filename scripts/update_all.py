#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从指定直播源提取播放地址，写入 all.m3u 对应频道，输出 all-1.m3u。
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
    "yang": "https://iptv.yang-1989.xyz/playlist.m3u",
    "eric": "https://github.chenc.dev/raw.githubusercontent.com/CKL1211/eric/refs/heads/master/MyIPTV.m3u",
    "passwd": "https://www.mpd.cc.cd/passwd.m3u",
    "aptv": "https://caonima.898757.xyz/sub/BDe6Mmqkwotc/playlist.m3u?profile=aptv",
    "kulao": "https://iptv543.com/bbb.php",
    "Hrtv": "https://hrtv.118138.xyz/tv_proxy.m3u",
}

TARGETS = {
    # --- 从 aptv 提取 ---
    "PopC": ("aptv", ["PopC", "POPC", "popc", "Pop C"]),
    "THRILL": ("aptv", ["THRILL", "Thrill", "thrill"]),
    "thrill": ("aptv", ["THRILL", "Thrill", "thrill"]),

    # --- 从 yang 提取 ---
    "Now新闻台": ("yang", ["Now新闻台", "Now 新闻台", "Now新聞台", "Now 新聞台", "NOW新闻台", "NOW新聞台"]),
    "龙祥时代": ("yang", ["龍祥時代", "龙祥时代", "龍祥", "龙祥"]),
    "龍祥時代": ("yang", ["龍祥時代", "龙祥时代", "龍祥", "龙祥"]),
    "CINEMAX": ("yang", ["CINEMAX", "Cinemax", "cinemax"]),
    "cinemax": ("yang", ["CINEMAX", "Cinemax", "cinemax"]),
    "东森电影": ("yang", ["东森电影", "東森電影", "东森电影台", "東森電影台"]),
    "動物星球": ("yang", ["動物星球", "动物星球", "Animal Planet", "AnimalPlanet"]),
    "Love Nature 4K": ("yang", ["Love Nature 4K", "Love Nature", "LoveNature", "Love Nature HD"]),
    "Now Sports 精選": ("yang", ["Now Sports 精選", "Now Sports精选", "Now Sports", "Now体育精选"]),
    "愛爾達體育1": ("yang", ["愛爾達體育1", "愛爾達體育1台", "爱尔达体育1", "爱尔达体育1台", "ELTA體育1"]),
    "愛爾達體育2": ("yang", ["愛爾達體育2", "愛爾達體育2台", "爱尔达体育2", "爱尔达体育2台", "ELTA體育2"]),
    "愛爾達體育3": ("yang", ["愛爾達體育3", "愛爾達體育3台", "爱尔达体育3", "爱尔达体育3台", "ELTA體育3"]),
    "愛爾達體育4": ("yang", ["愛爾達體育4", "愛爾達體育4台", "爱尔达体育4", "爱尔达体育4台", "ELTA體育4"]),
    "緯來體育": ("yang", ["緯來體育", "緯來體育台", "纬来体育", "纬来体育台", "VL Sports"]),
    "翡翠台": ("yang", ["翡翠台", "翡翠臺", "TVB翡翠台", "TVB 翡翠台", "TVB Jade", "Jade"]),
    "无线新闻台": ("yang", ["无线新闻台", "無綫新聞台", "無線新聞台", "无线新闻", "無線新聞", "無綫新聞", "TVB新闻台", "TVB新聞台", "TVB News"]),
    "TVB plus": ("yang", ["TVB plus", "TVB Plus", "TVB+", "TVB PLUS", "tvb plus", "tvb+", "無綫Plus", "无线Plus"]),

    # --- 从 kulao 提取 ---
    "天映頻道": ("kulao", ["天映頻道", "天映频道", "天映", "天映电影", "天映電影", "Celestial Movies"]),
    "TVN": ("kulao", ["TVN", "tvN", "tvn", "TVn"]),
    "tvn": ("kulao", ["tvn", "tvN", "TVN"]),
    "Catchplay电影台": ("kulao", ["catchplay", "CatchPlay", "catchplay电影", "catchplay电影台", "CATCHPLAY", "CATCHPLAY電影台"]),
    "catchplay电影台": ("kulao", ["catchplay", "CatchPlay", "catchplay电影", "catchplay电影台", "CATCHPLAY", "CATCHPLAY電影台"]),
    "CATCHPLAY電影台": ("kulao", ["catchplay", "CatchPlay", "catchplay电影", "catchplay电影台", "CATCHPLAY", "CATCHPLAY電影台"]),
    "catchplay": ("kulao", ["catchplay", "CatchPlay", "CATCHPLAY"]),
    "Catchplay": ("kulao", ["catchplay", "CatchPlay", "CATCHPLAY"]),
    "CATCHPLAY": ("kulao", ["catchplay", "CatchPlay", "CATCHPLAY"]),

    # --- 从 aptv 提取（原 huashijie 频道） ---
    "Now星影": ("aptv", ["Now星影", "Now 星影", "Now星影台", "Now 爆谷星影台", "Now爆谷星影台", "NOW星影粤", "NOW星影"]),
    "Now爆谷": ("aptv", ["Now爆谷", "Now 爆谷", "Now爆谷台", "Now 爆谷台", "NOW爆谷粤", "NOW爆谷"]),
    "BBC EARTH": ("aptv", ["BBC EARTH", "BBC EARTH HD", "BBCEarth", "BBC Earth", "BBC地球"]),
    "探索頻道": ("aptv", ["Discovery Channel", "探索頻道", "探索频道", "Discovery"]),
    "KIX": ("aptv", ["KIX", "kix", "Kix"]),
    "美亚电影台": ("aptv", ["美亚电影台", "美亚电影", "美亞電影台", "美亞電影"]),

    # --- 从 eric 提取 ---
    "CHC动作电影": ("eric", ["CHC动作电影", "CHC動作電影", "CHC动作", "CHC動作"]),
    "CHC家庭影院": ("eric", ["CHC家庭影院", "CHC家庭"]),
    "CHC影迷电影": ("eric", ["CHC影迷电影", "CHC影迷"]),
    "BesTV4K电影": ("eric", ["BesTV4K电影", "BesTV4K電影", "BestTV4K电影", "BestTV4K電影"]),
    "南国都市": ("eric", ["南国都市", "南國都市", "南国都市4K", "南國都市4K"]),
    "BesTV4K记录": ("eric", ["BesTV4K记录", "BesTV4K紀錄", "BestTV4K记录", "BestTV4K紀錄"]),
    "求索记录": ("eric", ["求索记录", "求索紀錄", "Discovery Science", "Discovery"]),
}

TARGET_GROUPS = {
    "Now新闻台": "HK",
    "PopC": "MV",
    "BBC EARTH": "Discovery",
    "天映頻道": "MV",
    "探索頻道": "Discovery",
    "翡翠台": "HK",
    "无线新闻台": "HK",
    "TVB plus": "HK",

    "KIX": "MV",
    "TVN": "HK", "tvn": "HK",
    "THRILL": "MV", "thrill": "MV",

    "Catchplay电影台": "MV", "catchplay电影台": "MV", "CATCHPLAY電影台": "MV",
    "catchplay": "MV", "Catchplay": "MV", "CATCHPLAY": "MV",

    "龙祥时代": "MV", "龍祥時代": "MV",
    "CINEMAX": "MV", "cinemax": "MV",
    "东森电影": "MV",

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
    return re.sub(r"[\s　_\-—·・:：,，.。()（）\[\]【】「」『』]+", "", value)


def valid_url(value: str) -> bool:
    value = value.strip()
    return value.startswith(("http://", "https://", "rtmp://", "rtsp://"))


def is_vtt_url(value: str) -> bool:
    v = value.strip().lower()
    if not valid_url(v):
        return False
    if re.search(r"\.(m3u8|m3u|ts|flv|mp4|mkv|rtp)(\?|$)", v):
        return False
    return ("vtt" in v) or ("webvtt" in v) or ("subtitle" in v)


def parse_extinf_playlist(content: str) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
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
                if key:
                    result.setdefault(key, []).append(s)
            pending_names = []
        elif not s.startswith("#"):
            pending_names = []
    return result


def parse_text_playlist(content: str) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for raw_line in content.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        found = False
        for separator in (",", "$", "|", "\t"):
            if separator in line:
                name, candidate = line.split(separator, 1)
                candidate = candidate.strip()
                if separator in candidate:
                    candidate = candidate.split(separator, 1)[0].strip()
                if valid_url(candidate):
                    result.setdefault(normalize(name.strip()), []).append(candidate)
                    found = True
                    break
        if found:
            continue

        parts = line.split()
        if len(parts) >= 2 and valid_url(parts[-1]):
            name = " ".join(parts[:-1])
            result.setdefault(normalize(name.strip()), []).append(parts[-1])

    return result


def parse_source(content: str) -> dict[str, list[str]]:
    result = parse_extinf_playlist(content)
    for key, values in parse_text_playlist(content).items():
        result.setdefault(key, []).extend(values)
    return result


def find_candidates(source_index, aliases, vtt_only=False):
    def filter_urls(urls):
        if vtt_only:
            return [u for u in urls if is_vtt_url(u)]
        return [u for u in urls if valid_url(u)]
    out = []
    for alias in aliases:
        key = normalize(alias)
        for u in filter_urls(source_index.get(key, [])):
            if u not in out:
                out.append(u)
    if out:
        return out
    for alias in aliases:
        key = normalize(alias)
        for src_key, urls in source_index.items():
            if key in src_key:
                for u in filter_urls(urls):
                    if u not in out:
                        out.append(u)
    return out


def _fetch_bytes(url, limit=262144, timeout=10):
    req = Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Range": f"bytes=0-{limit - 1}",
    })
    with urlopen(req, timeout=timeout) as resp:
        return resp.read(limit)


def _is_media(data):
    if len(data) < 188:
        return False
    head = data[:512].lower()
    if b"<html" in head or b"<!doctype" in head or head.lstrip().startswith(b"{"):
        return False
    if data[0] == 0x47 and len(data) > 376 and data[188] == 0x47:
        return True
    if b"ftyp" in data[:32] or b"moof" in data[:64]:
        return True
    if data[:3] == b"FLV":
        return True
    if data[0] == 0xFF and (data[1] & 0xF0) in (0xF0, 0xE0):
        return True
    return len(data) >= 32768


def probe_stream(url):
    """Verify a stream really plays: playlist parses and a segment
    returns real media bytes."""
    try:
        data = _fetch_bytes(url)
    except Exception:
        return False
    if not data:
        return False
    if b"#EXTM3U" in data[:4096]:
        from urllib.parse import urljoin
        lines = [l.strip() for l in data.decode("utf-8", errors="ignore").splitlines()
                 if l.strip() and not l.startswith("#")]
        if not lines:
            return False
        target = urljoin(url, lines[-1])
        if target == url:
            return False
        if ".m3u8" in target.lower():
            return probe_stream(target)
        try:
            return _is_media(_fetch_bytes(target, limit=131072))
        except Exception:
            return False
    return _is_media(data)


def find_source_url(source_index, aliases, vtt_only=False):
    candidates = find_candidates(source_index, aliases, vtt_only=vtt_only)
    if not candidates:
        return None
    if vtt_only:
        return candidates[0]
    for u in candidates[:6]:
        if probe_stream(u):
            return u
    # None verified from this runner: return None so caller keeps the
    # old URL instead of replacing it with an unverified one.
    return None


def find_url_cross_source(primary_key, aliases, source_indexes, vtt_only=False):
    """Probe candidates from the primary source first; if none plays,
    fall back to the same channel in every other source.
    Returns (url, source_key) or (None, primary_key)."""
    order = [primary_key] + [k for k in source_indexes if k != primary_key]
    for key in order:
        idx = source_indexes.get(key, {})
        if not idx:
            continue
        url = find_source_url(idx, aliases, vtt_only=vtt_only)
        if url:
            return url, key
    return None, primary_key


def parse_group(extinf: str) -> str | None:
    match = re.search(r'group-title="([^"]*)"', extinf, re.I)
    return match.group(1).strip() if match else None


def replace_target_urls(original: str, source_indexes: dict[str, dict[str, list[str]]], source_errors: dict[str, str]) -> tuple[str, dict]:
    newline = "\r\n" if "\r\n" in original else "\n"
    lines = original.splitlines()
    updated: list[str] = []

    stats = {
        "changed": [],
        "same": [],
        "missing": [],
        "skipped_group": [],
    }

    i = 0
    while i < len(lines):
        line = lines[i]
        updated.append(line)

        if line.startswith("#EXTINF"):
            display_name = line.split(",", 1)[1].strip() if "," in line else ""

            if display_name in TARGETS:
                target_cfg = TARGETS[display_name]
                source_key = target_cfg[0]
                aliases = target_cfg[1]
                vtt_only = bool(target_cfg[2]) if len(target_cfg) > 2 else False

                actual_group = parse_group(line)
                expected_group = TARGET_GROUPS.get(display_name, "")

                actual_g = actual_group.strip().casefold() if actual_group else ""
                expected_g = expected_group.strip().casefold()

                if actual_g != expected_g:
                    stats["skipped_group"].append((display_name, actual_group, expected_group))
                else:
                    if False:
                        pass
                    else:
                        new_url, used_source = find_url_cross_source(
                            source_key, aliases, source_indexes, vtt_only=vtt_only)
                        if new_url and used_source != source_key:
                            print(f"  [跨源兜底] {display_name}: {source_key} 不能播，改用 {used_source}")
                        source_key = used_source
                        if not new_url:
                            if vtt_only:
                                missing_reason = f"在源 {source_key} 中未找到匹配别名的 WebVTT 字幕链接"
                            else:
                                missing_reason = "所有源中均未找到能播放的地址"

                    j = i + 1
                    while j < len(lines) and (not lines[j].strip() or lines[j].lstrip().startswith("#")):
                        if lines[j].lstrip().startswith("#EXTINF"):
                            break
                        updated.append(lines[j])
                        j += 1

                    is_valid_url_line = j < len(lines) and valid_url(lines[j].strip()) and not lines[j].lstrip().startswith("#EXTINF")

                    if is_valid_url_line:
                        old_url = lines[j].strip()
                        if new_url:
                            updated.append(new_url)
                            if old_url != new_url:
                                stats["changed"].append((display_name, old_url, new_url, source_key))
                            else:
                                stats["same"].append(display_name)
                        else:
                            updated.append(lines[j])
                            stats["missing"].append((display_name, missing_reason))
                        i = j + 1
                        continue
                    else:
                        if new_url:
                            updated.append(new_url)
                            stats["changed"].append((display_name, "(无)", new_url, source_key))
                        else:
                            stats["missing"].append((display_name, "原文件中缺少播放地址，且源中未找到"))
                        i = j
                        continue
        i += 1

    result = newline.join(updated)
    if original.endswith(("\n", "\r")):
        result += newline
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

    source_indexes: dict[str, dict[str, list[str]]] = {}
    source_errors: dict[str, str] = {}

    print("【源站抓取状态】")
    for key, url in SOURCES.items():
        try:
            content = fetch_text(url, f"{key}直播源")
            source_indexes[key] = parse_source(content)
            total_unique = len(source_indexes[key])
            print(f"  - {key:10s} : ✅ 成功，解析到 {total_unique:3d} 个频道名称")
        except Exception as e:
            err_msg = str(e).split("：", 1)[-1]
            print(f"  - {key:10s} : ❌ 失败！({err_msg})")
            source_errors[key] = err_msg
            source_indexes[key] = {}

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
        rows = [(n, o, nw, src) for n, o, nw, src in stats["changed"]]
        print_table(["频道名称", "旧地址", "新地址", "提取源"], rows, max_col_widths={1: 45, 2: 45})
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

    if stats["changed"]:
        print(f"\n📊 [提取源汇总]：")
        source_summary = {}
        for name, _, _, src in stats["changed"]:
            source_summary.setdefault(src, []).append(name)

        for src, names in source_summary.items():
            print(f"  📡 源 [{src}] 提取了 {len(names)} 个频道：")
            print(f"     {', '.join(names)}")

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
