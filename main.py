#!/usr/bin/env python3
"""主程序：抓取 → 去重 → 翻译 → 汇总 → 发邮件。由 cron 定时调用。"""
import json
import logging
import sqlite3
import sys
import traceback
from datetime import datetime, timedelta
from pathlib import Path

BASE = Path(__file__).parent
LOG_DIR = BASE / "logs"
LOG_DIR.mkdir(exist_ok=True)
DB_FILE = BASE / "pushed.db"
KEEP_DAYS = 7

import scraper
import translate
import mailer


def run_name():
    h = datetime.now().hour
    if 5 <= h < 11:
        return "早间版"
    if 11 <= h < 17:
        return "午间版"
    return "晚间版"


def load_pushed():
    """返回已推送过的帖子 URL 集合；顺带清理超过保留期的记录。"""
    conn = sqlite3.connect(DB_FILE)
    conn.execute("CREATE TABLE IF NOT EXISTS pushed (url TEXT PRIMARY KEY, pushed_at TEXT)")
    cutoff = (datetime.now() - timedelta(days=KEEP_DAYS + 1)).isoformat()
    conn.execute("DELETE FROM pushed WHERE pushed_at < ?", (cutoff,))
    rows = conn.execute("SELECT url FROM pushed").fetchall()
    conn.commit()
    conn.close()
    return {r[0] for r in rows}


def mark_pushed(urls):
    now = datetime.now().isoformat()
    conn = sqlite3.connect(DB_FILE)
    conn.executemany("INSERT OR IGNORE INTO pushed (url, pushed_at) VALUES (?, ?)",
                     [(u, now) for u in urls])
    conn.commit()
    conn.close()


def main():
    logfile = LOG_DIR / f"run_{datetime.now():%Y%m%d_%H%M%S}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(logfile, encoding="utf-8"),
                  logging.StreamHandler(sys.stdout)],
    )
    log = logging.getLogger("twitter-bot")
    log.info(f"===== 开始执行（日志: {logfile.name}）=====")

    with open(BASE / "config.json", encoding="utf-8") as f:
        cfg = json.load(f)

    try:
        items = scraper.scrape(cfg)
        log.info(f"抓取到 {len(items)} 条推文")

        # 跨次去重：最近 7 天推送过的不再推
        pushed = load_pushed()
        new_items = [t for t in items if t["url"] not in pushed]
        skipped = len(items) - len(new_items)
        log.info(f"过滤掉 {skipped} 条已推送过的，剩余 {len(new_items)} 条新内容")

        if not new_items:
            note = "本次抓取到的帖子都在最近 7 天内推送过，暂无新增内容。"
            log.info(note)
            mailer.send(cfg, f"{run_name()}（{datetime.now():%m月%d日 %H:%M}）", [], note=note)
            return 0

        log.info("开始翻译...")
        for i, t in enumerate(new_items):
            t["zh"] = translate.translate_text(t["text"], cfg)
            log.info(f"  [{i+1}/{len(new_items)}] {t['author'][:24]} 翻译完成")

        name = f"{run_name()}（{datetime.now():%m月%d日 %H:%M}）"
        mailer.send(cfg, name, new_items)
        mark_pushed([t["url"] for t in new_items])  # 发送成功后才标记
        log.info("===== 任务完成 =====")
        return 0
    except Exception as e:
        log.error(f"任务失败: {e}\n{traceback.format_exc()}")
        # 尝试发一封故障通知邮件
        try:
            mailer.send(cfg, f"{run_name()}（故障通知）", [],
                        note=f"本次抓取失败：{e}\n请检查代理、Cookie 或网络。日志: {logfile.name}")
        except Exception as e2:
            log.error(f"故障通知邮件也发送失败: {e2}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
