#!/usr/bin/env python3
"""把用户粘贴的机场订阅内容转换成 mihomo (Clash Meta) 配置。

支持的输入格式：
  1. base64 编码的订阅（解码后可能是 Clash YAML 或协议链接列表）
  2. 直接可读的 Clash YAML
  3. 协议链接列表：ss://  vmess://  trojan://  vless://  hysteria2://

用法：把订阅内容保存到 subscription.txt，然后运行本脚本生成 /etc/mihomo/config.yaml
"""
import base64
import json
import re
import sys
import urllib.parse
from pathlib import Path

SUBFILE = Path("/root/twitter-bot/subscription.txt")
OUT = Path("/etc/mihomo/config.yaml")


def try_b64_decode(s: str):
    s = s.strip()
    try:
        b = base64.b64decode(s, validate=True)
        text = b.decode("utf-8", errors="replace")
        if re.match(r"^(proxies:|ss://|vmess://|trojan://|vless://|hysteria2?://)", text, re.I):
            return text
    except Exception:
        pass
    return s


def parse_ss(uri: str, idx: int):
    u = urllib.parse.urlparse(uri)
    name = urllib.parse.unquote(u.fragment) or f"SS-{idx}"
    if u.username:  # SIP002: ss://method:pass@host:port
        method, password = urllib.parse.unquote(u.username), urllib.parse.unquote(u.password or "")
        return {"name": name, "type": "ss", "server": u.hostname, "port": u.port or 443,
                "cipher": method, "password": password}
    # 旧式: ss://base64(method:pass)@host:port
    raw = base64.b64decode(u.username + "=" * (-len(u.username) % 4)).decode()
    method, _, password = raw.partition(":")
    return {"name": name, "type": "ss", "server": u.hostname, "port": u.port or 443,
            "cipher": method, "password": password}


def parse_vmess(uri: str, idx: int):
    raw = uri[len("vmess://"):]
    cfg = json.loads(base64.b64decode(raw + "=" * (-len(raw) % 4)).decode())
    node = {"name": cfg.get("ps") or f"VMess-{idx}", "type": "vmess",
            "server": cfg["add"], "port": int(cfg["port"]), "uuid": cfg["id"],
            "alterId": int(cfg.get("aid", 0)), "cipher": cfg.get("scy", "auto")}
    net = cfg.get("net", "tcp")
    tls = cfg.get("tls", "")
    if net == "ws":
        node["network"] = "ws"
        node["ws-opts"] = {"path": cfg.get("path", "/")}
        host = cfg.get("host")
        if host:
            node["ws-opts"]["headers"] = {"Host": host}
    if tls == "tls":
        node["tls"] = True
        node["servername"] = cfg.get("sni") or cfg.get("host") or cfg["add"]
    return node


def parse_trojan(uri: str, idx: int):
    u = urllib.parse.urlparse(uri)
    q = urllib.parse.parse_qs(u.query)
    node = {"name": urllib.parse.unquote(u.fragment) or f"Trojan-{idx}", "type": "trojan",
            "server": u.hostname, "port": u.port or 443, "password": urllib.parse.unquote(u.username)}
    sni = q.get("sni") or q.get("peer")
    node["sni"] = sni[0] if sni else node["server"]
    if q.get("type", ["tcp"])[0] == "ws":
        node["network"] = "ws"
        node["ws-opts"] = {"path": q.get("path", ["/"])[0]}
        if q.get("host"):
            node["ws-opts"]["headers"] = {"Host": q["host"][0]}
    return node


def parse_vless(uri: str, idx: int):
    u = urllib.parse.urlparse(uri)
    q = urllib.parse.parse_qs(u.query)
    node = {"name": urllib.parse.unquote(u.fragment) or f"VLESS-{idx}", "type": "vless",
            "server": u.hostname, "port": u.port or 443, "uuid": urllib.parse.unquote(u.username),
            "udp": True}
    flow = q.get("flow")
    if flow:
        node["flow"] = flow[0]
    security = q.get("security", ["none"])[0]
    if security == "reality":
        node["tls"] = True
        node["reality-opts"] = {"public-key": q.get("pbk", [""])[0],
                                "short-id": q.get("sid", [""])[0]}
        node["servername"] = q.get("sni", [node["server"]])[0]
    elif security == "tls":
        node["tls"] = True
        node["servername"] = q.get("sni", [node["server"]])[0]
    if q.get("type", ["tcp"])[0] == "ws":
        node["network"] = "ws"
        node["ws-opts"] = {"path": q.get("path", ["/"])[0]}
        if q.get("host"):
            node["ws-opts"]["headers"] = {"Host": q["host"][0]}
    return node


def parse_hysteria2(uri: str, idx: int):
    u = urllib.parse.urlparse(uri)
    q = urllib.parse.parse_qs(u.query)
    node = {"name": urllib.parse.unquote(u.fragment) or f"HY2-{idx}", "type": "hysteria2",
            "server": u.hostname, "port": u.port or 443,
            "password": urllib.parse.unquote(u.username or "")}
    if q.get("insecure", ["0"])[0] == "1":
        node["skip-cert-verify"] = True
    sni = q.get("sni")
    if sni:
        node["sni"] = sni[0]
    return node


PARSERS = [
    (re.compile(r"^ss://", re.I), parse_ss),
    (re.compile(r"^vmess://", re.I), parse_vmess),
    (re.compile(r"^trojan://", re.I), parse_trojan),
    (re.compile(r"^vless://", re.I), parse_vless),
    (re.compile(r"^hysteria2?://", re.I), parse_hysteria2),
]


def convert_lines(text: str):
    proxies = []
    idx = 0
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for pat, fn in PARSERS:
            if pat.match(line):
                try:
                    proxies.append(fn(line, idx))
                    idx += 1
                except Exception as e:
                    print(f"[warn] 跳过无法解析的节点: {line[:40]}... ({e})")
                break
    return proxies


def main():
    if not SUBFILE.exists():
        print(f"错误：找不到 {SUBFILE}，请先把订阅内容粘贴进去")
        sys.exit(1)
    raw = SUBFILE.read_text(encoding="utf-8", errors="replace").strip()
    decoded = try_b64_decode(raw)
    print(f"原始输入 {len(raw)} 字符 -> 解码后 {len(decoded)} 字符")

    if re.match(r"^\s*proxies:", decoded, re.I):
        # 本身就是 Clash 配置，直接使用
        OUT.write_text(decoded, encoding="utf-8")
        print(f"检测到完整 Clash 配置，已直接写入 {OUT}")
        sys.exit(0)

    proxies = convert_lines(decoded)
    if not proxies:
        print("错误：没有解析出任何节点。请确认 subscription.txt 内容是订阅返回的原文。")
        sys.exit(1)
    print(f"解析出 {len(proxies)} 个节点")

    config = {
        "mixed-port": 7890,
        "allow-lan": False,
        "mode": "rule",
        "log-level": "warning",
        "ipv6": False,
        "proxies": proxies,
        "proxy-groups": [
            {"name": "PROXY", "type": "select", "proxies": ["AUTO"] + [p["name"] for p in proxies]},
            {"name": "AUTO", "type": "url-test",
             "proxies": [p["name"] for p in proxies],
             "url": "https://www.gstatic.com/generate_204",
             "interval": 300, "tolerance": 50},
        ],
        "rules": ["MATCH,PROXY"],
    }
    OUT.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已生成 mihomo 配置 -> {OUT}（HTTP/SOCKS5 混合端口 7890，自动测速选节点）")


if __name__ == "__main__":
    main()
