#!/usr/bin/env python3
"""X (Twitter) 搜索爬虫：用 twscrape 直接调用 X 内部 GraphQL 接口。

- 关键词按分类组织（ai / tech / dev），每类有固定配额
- 主题相关性过滤，剔除与 AI/科技/编程无关的帖子
- 按热度打分排序，输出 Top N
"""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from twscrape import API

BASE = Path(__file__).parent


def load_config():
    with open(BASE / "config.json", encoding="utf-8") as f:
        return json.load(f)


async def _async_scrape(tw):
    st = json.loads((BASE / tw["storage_state"]).read_text(encoding="utf-8"))
    cookies = json.dumps({c["name"]: c["value"] for c in st["cookies"]})

    api = API(proxy=tw.get("proxy"))
    await api.pool.add_account_cookies("yimingccr", cookies)

    keywords = tw["keywords"]
    if isinstance(keywords, list):  # 兼容旧格式
        keywords = {"all": keywords}

    tweets = {}
    cat_of = {}
    kw_of = {}
    import time as _time
    for cat, kws in keywords.items():
        for kw in kws:
            print(f"[scrape] [{cat}] {kw} ({_time.strftime('%H:%M:%S')})")
            try:
                async for t in api.search(kw, limit=20, kv={"product": "Top"}):
                    if t.url and t.url not in tweets:
                        tweets[t.url] = t
                        cat_of[t.url] = cat
                        kw_of[t.url] = kw
            except Exception as e:
                print(f"[warn] [{cat}] {kw} 搜索异常: {type(e).__name__}: {str(e)[:120]}")
            await asyncio.sleep(8)  # 间隔 8 秒，避免触发限流

    # ---- 关注博主：抓他们最新的帖子 ----
    for uname in tw.get("follow_users", []):
        print(f"[scrape] [follow] @{uname} ({_time.strftime('%H:%M:%S')})")
        try:
            u = await api.user_by_login(uname)
            if not u:
                print(f"[warn] 用户 @{uname} 不存在，跳过")
            else:
                async for t in api.user_tweets(u.id, limit=10):
                    # 转发推文解包成原帖，避免空内容和重复计分
                    if t.retweetedTweet:
                        t = t.retweetedTweet
                    if t.url and t.url not in tweets:
                        tweets[t.url] = t
                        cat_of[t.url] = "follow"
                        kw_of[t.url] = f"@{uname}"
        except Exception as e:
            print(f"[warn] @{uname} 抓取异常: {type(e).__name__}: {str(e)[:120]}")
        await asyncio.sleep(8)

    if not tweets:
        raise RuntimeError("没有抓到任何推文（账号可能被限流或 Cookie 失效）")

    now = datetime.now(timezone.utc)
    max_age_h = tw.get("max_age_hours", 96)
    filter_terms = [t.lower() for t in tw.get("filter_terms", [])]
    bypass = tw.get("filter_bypass_likes", 300)

    items = []
    for url, t in tweets.items():
        age_limit = max_age_h
        if cat_of.get(url) == "follow":
            age_limit = tw.get("follow_max_age_hours", 168)
        if t.date is not None and now - t.date > timedelta(hours=age_limit):
            continue
        text = (t.rawContent or "").strip()
        low = text.lower()
        relevant = any(term in low for term in filter_terms)
        if not relevant and (t.likeCount or 0) < bypass:
            continue  # 与主题无关且热度不高，过滤掉
        score = (t.likeCount or 0) * 3 + (t.retweetCount or 0) * 5 \
            + (t.replyCount or 0) * 1 + (t.bookmarkedCount or 0) * 1
        items.append({
            "text": text,
            "category": cat_of.get(url, "all"),
            "author": f"{getattr(t.user, 'displayname', '') or ''} @{t.user.username}".strip(),
            "time": t.date.isoformat() if t.date else "",
            "url": url,
            "replies": t.replyCount or 0,
            "retweets": t.retweetCount or 0,
            "likes": t.likeCount or 0,
            "views": t.viewCount or 0,
            "bookmarks": t.bookmarkedCount or 0,
            "score": score,
            "keyword": kw_of.get(url, ""),
            "lang": t.lang or "",
        })

    items.sort(key=lambda x: x["score"], reverse=True)

    # 分类配额：每类取前 N 条；某类不足时用其他类高分帖补足
    quotas = tw.get("quotas") or {}
    total = tw["top_n"]
    picked, picked_urls = [], set()
    if quotas:
        for cat, q in quotas.items():
            for x in [i for i in items if i["category"] == cat][:q]:
                picked.append(x)
                picked_urls.add(x["url"])
    rest = [x for x in items if x["url"] not in picked_urls]
    while len(picked) < total and rest:
        picked.append(rest.pop(0))

    print(f"[scrape] 去重后 {len(tweets)} 条，相关性过滤后 {len(picked)} 条入榜")
    return picked


def scrape(cfg):
    tw = cfg["twitter"]
    return asyncio.run(_async_scrape(tw))


if __name__ == "__main__":
    cfg = load_config()
    for t in scrape(cfg):
        cat = t["category"]
        print(f"[{cat}] {t['score']:>6}  👍{t['likes']:<6} 🔁{t['retweets']:<6} "
              f"👁{t['views']:<8} | {t['author'][:22]} | {t['text'][:55]}")
