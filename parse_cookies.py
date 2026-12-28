#!/usr/bin/env python3
"""把 Chrome DevTools 复制的 Cookie 表格文本转换为 Playwright storage_state JSON。

输入格式（Tab 分隔，空单元格可能缺列）：
    name  value  domain  path  expires  size  httpOnly  secure  sameSite  partitionKey  priority
其中 httpOnly/secure 用 ✓ 表示，expires 为 ISO8601 或 "Session"。
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).parent
RAW = BASE / "cookies_raw.txt"
OUT = BASE / "storage_state.json"


def parse_ts(s: str):
    if not s or s.lower() == "session":
        return -1
    s = s.strip().replace("Z", "+00:00")
    try:
        return int(datetime.fromisoformat(s).timestamp())
    except ValueError:
        return -1


def parse_line(line: str):
    cols = [c.strip() for c in line.split("\t")]
    cols = [c for c in cols if c != ""]  # 去掉空单元格后按顺序判定
    if len(cols) < 6:
        return None
    name, value, domain, path, expires, size = cols[:6]
    rest = cols[6:]
    http_only = False
    secure = False
    same_site = None
    for token in rest:
        if token == "✓" and not http_only:
            http_only = True
        elif token == "✓":
            secure = True
        elif token in ("None", "Lax", "Strict") and same_site is None:
            same_site = token
    # personalization_id 这类值在 DevTools 里会带引号显示，去掉多余引号
    if value.startswith('"') and value.endswith('"'):
        value = value[1:-1]
    cookie = {
        "name": name,
        "value": value,
        "domain": domain,
        "path": path or "/",
        "expires": parse_ts(expires),
        "httpOnly": http_only,
        "secure": secure,
    }
    if same_site:
        cookie["sameSite"] = same_site
    return cookie


def main():
    cookies = []
    with open(RAW, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            c = parse_line(line)
            if c:
                cookies.append(c)
    state = {"cookies": cookies, "origins": []}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    print(f"解析出 {len(cookies)} 个 cookie，已写入 {OUT}")
    for c in cookies:
        print(f"  - {c['name']} (domain={c['domain']}, expires={c['expires']})")


if __name__ == "__main__":
    main()
