#!/usr/bin/env python3
"""翻译模块：把推文翻成中文。

provider 可选：
  - mymemory : MyMemory 免费接口，无需密钥（默认，国内可直连）
  - google   : Google 翻译非官方接口（国内直连不通，需走代理）
  - deepl    : DeepL Free API，需要 config 里填 deepl_key
"""
import json
import urllib.parse
import urllib.request

MYMEMORY_URL = "https://api.mymemory.translated.net/get"
GOOGLE_URL = "https://translate.googleapis.com/translate_a/single"
DEEPL_URL = "https://api-free.deepl.com/v2/translate"

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}


def _opener_with_proxy(proxy):
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy})
        )
    return urllib.request.build_opener()


def translate_mymemory(text, proxy=None):
    # 单次最多约 500 字符
    q = text[:450]
    params = urllib.parse.urlencode({"q": q, "langpair": "autodetect|zh-CN"})
    opener = _opener_with_proxy(proxy)
    with opener.open(MYMEMORY_URL + "?" + params, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    if data.get("responseStatus") != 200:
        raise RuntimeError(f"MyMemory 翻译失败: {data.get('responseDetails')}")
    return data["responseData"]["translatedText"]


def translate_google(text, proxy=None):
    params = urllib.parse.urlencode({
        "client": "gtx", "sl": "auto", "tl": "zh-CN", "dt": "t", "q": text,
    })
    opener = _opener_with_proxy(proxy)
    with opener.open(GOOGLE_URL + "?" + params, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    return "".join(seg[0] for seg in data[0] if seg and seg[0])


def translate_deepl(text, key, proxy=None):
    body = urllib.parse.urlencode({
        "text": text[:3000], "target_lang": "ZH", "auth_key": key,
    }).encode()
    req = urllib.request.Request(DEEPL_URL, data=body, headers=UA)
    opener = _opener_with_proxy(proxy)
    with opener.open(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["translations"][0]["text"]


def translate_text(text, cfg):
    """按配置选择翻译方式，失败时重试一次，再失败返回原文。"""
    if not text.strip():
        return ""
    # 纯中文/无字母内容不需要翻译
    has_latin = any("a" <= ch.lower() <= "z" for ch in text)
    if not has_latin:
        return text
    tcfg = cfg["translate"]
    provider = tcfg.get("provider", "mymemory")
    proxy = cfg["twitter"].get("proxy")
    for attempt in (1, 2):
        try:
            if provider == "deepl" and tcfg.get("deepl_key"):
                return translate_deepl(text, tcfg["deepl_key"], proxy)
            if provider == "google":
                return translate_google(text, proxy)
            return translate_mymemory(text, proxy)
        except Exception as e:
            if attempt == 2:
                print(f"[warn] 翻译失败({provider}): {e}")
                return text
            import time
            time.sleep(2)


if __name__ == "__main__":
    import sys
    cfg = {"translate": {"provider": "mymemory", "deepl_key": None},
           "twitter": {"proxy": None}}
    sample = sys.argv[1] if len(sys.argv) > 1 else "Hello world, AI is changing everything."
    print("原文:", sample)
    print("译文:", translate_text(sample, cfg))
