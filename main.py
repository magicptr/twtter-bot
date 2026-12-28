#!/usr/bin/env python3
"""主程序：抓取 → 翻译 → 汇总 → 发邮件。由 cron 定时调用。"""
import json
import logging
import sys
import traceback
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).parent
LOG_DIR = BASE / "logs"
LOG_DIR.mkdir(exist_ok=True)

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
        log.info(f"抓取到 {len(items)} 条推文，开始翻译...")
        for i, t in enumerate(items):
            t["zh"] = translate.translate_text(t["text"], cfg)
            log.info(f"  [{i+1}/{len(items)}] {t['author'][:24]} 翻译完成")
        name = f"{run_name()}（{datetime.now():%m月%d日 %H:%M}）"
        mailer.send(cfg, name, items)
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
