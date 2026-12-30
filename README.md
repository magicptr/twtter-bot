# X 热点邮件报告机器人（AI / 科技 / 编程）

每天定时抓取 X (Twitter) 上 **AI、科技、编程/后端** 方向的热门推文，
按热度排序、附中文翻译，生成 HTML 报告邮件发送到你的邮箱。

适合需要持续跟进 AI 和技术动态的学生/开发者。支持按方向分类配额，保证
编程类内容（Java / Spring / 后端等）在报告中占据固定比例。

## 功能

- 🕐 定时抓取（cron，默认每天 8:00 / 13:00 / 20:00）
- 📊 四大板块分类配额：AI / 科技 / 编程后端 / 关注博主
- 👤 关注博主名单：抓取知名 AI/科技/Java 圈账号的最新帖子
- 🔥 热度打分排序（点赞×3 + 转发×5 + 评论 + 收藏）
- 🎯 主题相关性过滤（内置 48 个过滤词，剔除无关帖子）
- ♻️ 跨次去重：SQLite 记录 7 天内已推送的帖子，绝不重复推送；内容不足 15 条时有多少发多少
- 🌐 任意语言原文 + 自动翻译成中文（Google 翻译）
- 📧 HTML 报告邮件，支持多收件人
- 🛡 故障自愈：任一步失败自动发故障通知邮件

## 工作原理

```
cron 定时任务
   └─ main.py
        ├─ scraper.py   twscrape 调 X 内部 GraphQL API 抓取热门推文
        │                （需要代理：大陆服务器无法直连 X）
        ├─ translate.py 逐条翻译成中文（Google 翻译，走代理）
        └─ mailer.py    生成 HTML 报告，通过 QQ 邮箱 SMTP 发送
```

- 抓取不走浏览器，直接调 X 的 Web 内部接口（twscrape），无指纹检测问题
- 需要：一个 X 账号的登录 Cookie、一个可用的代理（推荐 mihomo + 机场订阅）、一个 SMTP 发件邮箱

## 服务器部署（Ubuntu）

```bash
# 1. 克隆并安装
git clone <本仓库> && cd twitter-bot
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt

# 2. 配置代理（大陆服务器必须，海外服务器可跳过）
#    mihomo（Clash Meta）: https://github.com/MetaCubeX/mihomo/releases
#    把订阅内容转成 /etc/mihomo/config.yaml（可用 tools/gen_mihomo_config.py）
#    确保本机 127.0.0.1:7890 有 HTTP 代理

# 3. 配置凭据（这些文件不提交到 Git）
cp config.example.json config.json      # 填入邮箱地址、SMTP 授权码、收件人
# 导出 X 登录 Cookie（浏览器 F12 → Application → Cookies → x.com → 全选复制）
# 粘贴到 cookies_raw.txt，然后：
./venv/bin/python parse_cookies.py      # 生成 storage_state.json

# 4. 测试
./venv/bin/python scraper.py            # 只测试抓取
./venv/bin/python main.py               # 全流程 + 发一封真实邮件

# 5. 定时任务（每天 8:00 / 13:00 / 20:00）
crontab -e
# 加入：
# 0 8,13,20 * * * cd /path/to/twitter-bot && /path/to/twitter-bot/venv/bin/python main.py >> logs/cron.log 2>&1
```

## 配置说明（config.json）

| 键 | 说明 |
|----|------|
| `email.sender` | 发件 QQ 邮箱地址 |
| `email.auth_code` | QQ 邮箱 SMTP 授权码（不是登录密码） |
| `email.recipient` | 收件人，多个用逗号分隔 |
| `twitter.keywords` | 按分类组织的搜索关键词 |
| `twitter.quotas` | 每个分类在报告中的配额 |
| `twitter.follow_users` | 关注的博主用户名列表（单独板块） |
| `twitter.follow_max_age_hours` | 博主帖子时效（默认 168 小时） |
| `twitter.top_n` | 报告最多条数（内容不够时少于该数） |
| `twitter.max_age_hours` | 只收最近 N 小时内的帖子 |
| `twitter.filter_terms` | 主题相关词；不匹配且热度低的帖子被剔除 |
| `twitter.proxy` | 代理地址（如 `http://127.0.0.1:7890`） |
| `translate.provider` | 翻译源：`google`（推荐）/ `mymemory` / `deepl` |

## 目录结构

```
├── main.py            # 主程序：抓取 → 翻译 → 邮件
├── scraper.py         # X 搜索爬虫（twscrape）
├── translate.py       # 翻译模块
├── mailer.py          # 邮件模块（HTML 报告）
├── parse_cookies.py   # 浏览器导出的 Cookie 表格 → storage_state.json
├── gen_mihomo_config.py  # 订阅内容 → mihomo 配置（tools）
├── config.example.json   # 配置模板（复制为 config.json 填真实值）
└── requirements.txt
```

## 安全提醒

- `config.json`、`storage_state.json`、`cookies_raw.txt` 含敏感凭据，已在
  `.gitignore` 中排除，**切勿提交**。
- 服务器上建议 `chmod 600` 这些文件。
- X 的 auth_token 有效期约一年，失效后报告邮件会收到故障通知，按上述
  步骤重新导出 Cookie 即可。

## License

MIT
