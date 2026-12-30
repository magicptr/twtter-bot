#!/usr/bin/env python3
"""邮件模块：通过 QQ 邮箱 SMTP 发送 HTML 报告。"""
import html
import smtplib
from email.header import Header
from email.mime.text import MIMEText
from email.utils import formataddr


def fmt(n):
    """数字缩写：12345 -> 1.2万"""
    if n is None:
        return "0"
    if n >= 1e6:
        return f"{n / 1e6:.1f}M"
    if n >= 1e4:
        return f"{n / 1e4:.1f}万"
    if n >= 1e3:
        return f"{n / 1e3:.1f}K"
    return str(int(n))


def build_html(report_name, items, note=""):
    CAT_ZH = {"ai": "AI", "tech": "科技", "dev": "编程/后端", "follow": "关注博主", "all": "综合"}
    rows = []
    for i, t in enumerate(items, 1):
        text = html.escape(t.get("text", ""))
        zh = html.escape(t.get("zh", ""))
        author = html.escape(t.get("author", "").replace("\n", " · "))
        url = html.escape(t.get("url", ""))
        link = f'<a href="{url}">{url}</a>' if url else "(链接未获取)"
        cat = CAT_ZH.get(t.get("category", "all"), "综合")
        rows.append(f"""
<tr>
  <td style="padding:14px;border-bottom:1px solid #eee;vertical-align:top">
    <div style="font-weight:bold;font-size:15px;color:#1d9bf0">#{i} · <span style="background:#1d9bf0;color:#fff;border-radius:4px;padding:1px 8px;font-size:12px">{cat}</span> · 热度分 {t.get('score', 0)}</div>
    <div style="color:#536471;font-size:12px;margin:4px 0">{author} &nbsp;|&nbsp; {t.get('time', '')} &nbsp;|&nbsp; 关键词: {html.escape(t.get('keyword',''))}</div>
    <div style="font-size:14px;color:#0f1419;margin:6px 0;white-space:pre-wrap">{text}</div>
    <div style="font-size:14px;color:#111;background:#f7f9f9;padding:8px 10px;border-radius:6px;margin:6px 0;white-space:pre-wrap">🇨🇳 {zh}</div>
    <div style="font-size:12px;color:#536471;margin:6px 0">
      💬 {fmt(t.get('replies'))} &nbsp; 🔁 {fmt(t.get('retweets'))} &nbsp; ❤️ {fmt(t.get('likes'))} &nbsp; 👁 {fmt(t.get('views'))} &nbsp; 🔖 {fmt(t.get('bookmarks'))}
    </div>
    <div style="font-size:12px">{link}</div>
  </td>
</tr>""")
    note_html = f'<p style="color:#e67e22;font-size:13px">{html.escape(note)}</p>' if note else ""
    body = f"""
<html><body style="font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;background:#f2f4f7;margin:0;padding:20px">
<table width="100%" cellpadding="0" cellspacing="0"><tr><td align="center">
  <div style="max-width:720px;width:100%">
    <div style="background:linear-gradient(135deg,#1d9bf0,#0c7abf);color:#fff;padding:22px;border-radius:10px 10px 0 0">
      <h2 style="margin:0;font-size:20px">🤖 AI / 科技圈 · X 热点{html.escape(report_name)}</h2>
      <div style="font-size:13px;opacity:.85;margin-top:6px">按热度排序 · 原文附中文翻译 · 由 Twitter-Bot 自动生成</div>
    </div>
    <div style="background:#fff;border-radius:0 0 10px 10px;padding:6px 0">
      <table width="100%" cellpadding="0" cellspacing="0">{''.join(rows)}</table>
      {note_html}
      <div style="text-align:center;color:#9aa5ae;font-size:12px;padding:14px">本邮件由服务器定时任务自动发送 · 如不再需要可随时退订</div>
    </div>
  </div>
</td></tr></table>
</body></html>"""
    return body


def send(cfg, report_name, items, note=""):
    e = cfg["email"]
    sender = e["sender"]
    if not sender or "@" not in sender or "你的QQ" in sender:
        raise RuntimeError("config.json 里还没有填写 QQ 发件邮箱地址（email.sender）")

    subject = f"【AI/科技推特热点】{report_name} Top{len(items)}"
    html_body = build_html(report_name, items, note)

    msg = MIMEText(html_body, "html", "utf-8")
    msg["Subject"] = Header(subject, "utf-8")
    msg["From"] = formataddr((str(Header("Twitter-Bot", "utf-8")), sender))
    # 支持多个收件人：逗号分隔
    recipients = [r.strip() for r in e["recipient"].split(",") if r.strip()]
    msg["To"] = ", ".join(recipients)

    server = smtplib.SMTP_SSL(e["smtp_host"], e["smtp_port"], timeout=60)
    try:
        server.login(sender, e["auth_code"])
        server.sendmail(sender, recipients, msg.as_string())
        print(f"[mail] 邮件已发送 -> {', '.join(recipients)} ({subject})")
    finally:
        server.quit()


if __name__ == "__main__":
    import json
    from pathlib import Path
    cfg = json.loads((Path(__file__).parent / "config.json").read_text(encoding="utf-8"))
    demo = [{
        "text": "OpenAI just released a new model that can reason for days on a single problem.",
        "zh": "OpenAI 刚刚发布了一个新模型，可以针对单个问题连续推理数天。",
        "author": "TechCrunch @TechCrunch", "time": "2026-12-28T08:00:00Z",
        "url": "https://x.com/example/status/1", "score": 456,
        "replies": 120, "retweets": 890, "likes": 3400, "views": 210000,
        "bookmarks": 300, "keyword": "AI",
    }]
    send(cfg, "午间版", demo, note="测试邮件：如收到说明 SMTP 配置正确")
