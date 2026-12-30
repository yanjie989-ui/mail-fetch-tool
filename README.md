# mail-fetch-tool

海外邮箱收信辅助与到货验收工具箱：支持通过 **API 取件地址** 或 **OAuth 令牌（XOAUTH2 / IMAP）** 拉取收件箱与垃圾箱邮件，另附 **纯离线 2FA 动态码生成器** 与 **卡密整理分流工具**，方便下单后先核对账号可用情况。

[![self-check](https://github.com/yanjie989-ui/mail-fetch-tool/actions/workflows/selfcheck.yml/badge.svg)](https://github.com/yanjie989-ui/mail-fetch-tool/actions/workflows/selfcheck.yml)
![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## 功能特性

- 🔌 **API 取件地址解析**：`fetch.py` 直接请求取件接口，兼容 JSON 列表 / `{data|items|emails|messages}` 包装 / 纯文本行，支持自定义查询参数
- 🎫 **OAuth 令牌访问**：支持直接填 `access_token` 或填 `refresh_token + client_id` 自动换令牌，走 Outlook IMAP XOAUTH2 只读取信
- ✅ **自测清单**：`--self-check` 纯离线自检（RFC6238 测试向量、卡密解析、YAML 配置解析、API 响应规范化），不访问网络即可验证代码可用
- 📨 **邮件列表与正文查看**：控制台输出摘要，`--out result.json` 导出完整正文；默认只读不标已读（`--mark-seen` 可开启）
- 🔐 **2FA 离线算码**：`totp_2fa.py` 纯标准库 RFC6238 TOTP，支持单个密钥和批量 CSV 补码，密钥不上传任何服务器
- 🧹 **杂乱卡密整理**：`format_cards.py` 兼容 `----` / `---` / 逗号 / Tab / 竖线分隔，自动提取密码、2FA 密钥与 32 位取件 Token 并统计邮箱后缀

## 仓库文件说明

| 文件 | 作用 |
|---|---|
| `fetch.py` | API / OAuth 令牌双模式取件与离线自检主程序 |
| `totp_2fa.py` | 2FA 动态码本地离线生成（单个 + 批量 CSV） |
| `format_cards.py` | 卡密格式整理、自动分列导出 Excel 可读 CSV |
| `requirements.txt` | Python 依赖（仅 PyYAML，用于读取 YAML 配置） |
| `config.example.yaml` | 配置文件模板（复制为 `config.yaml` 使用） |
| `index.html` | GitHub Pages 在线图文指南（见文末链接） |

## 快速开始

1. 克隆仓库并安装依赖（Python 3.9+）：

   ```bash
   git clone https://github.com/yanjie989-ui/mail-fetch-tool.git
   cd mail-fetch-tool
   pip install -r requirements.txt
   ```

   > 也可直接下载 ZIP：`https://github.com/yanjie989-ui/mail-fetch-tool/archive/refs/heads/main.zip`
   > `totp_2fa.py` 和 `format_cards.py` 零第三方依赖；`fetch.py --self-check` 未装 PyYAML 时也能直接跑。

2. 配置凭证（复制示例配置并填入卡密信息）：

   ```bash
   cp config.example.yaml config.yaml
   # Windows 没有 cp 命令时用：copy config.example.yaml config.yaml
   ```

3. 运行离线自测（不需要填凭证也能跑通）：

   ```bash
   python fetch.py --self-check
   ```

4. 拉取邮件：

   ```bash
   python fetch.py --inbox
   python fetch.py --trash
   python fetch.py --inbox --limit 20 --out result.json   # 导出完整结果到 JSON
   python fetch.py --inbox --mark-seen                    # 可选：拉取后标记已读（默认不标记）
   ```

## 配置项（config.yaml）

| 字段 | 说明 |
|---|---|
| `mode` | `api`（取件地址）或 `token`（OAuth 令牌，走 IMAP XOAUTH2） |
| `address` | `api` 模式为完整取件接口 URL；`token` 模式为 access_token（或用 `refresh_token` 时可留空） |
| `api_params` | `api` 模式附加到 URL 上的查询参数（如 `email`、`type` 等，按接口要求填） |
| `fetch_trash` | `--inbox` 时是否同时拉取垃圾箱，默认 `true` |
| `limit` | 每个目录最多拉取邮件数，默认 `10` |
| `email` | `token` 模式必填：邮箱地址本身（用于 IMAP XOAUTH2 `user=` 字段） |
| `refresh_token` / `client_id` | `token` 模式可选：填这两项时自动向微软令牌接口刷新 access_token |
| `mark_seen` | 拉取后是否标记已读，默认 `false` |
| `trash_folder` | `token` 模式垃圾箱目录名，Outlook 默认 `Junk` |

## 离线小工具用法（纯标准库、完全本地）

### 1. `totp_2fa.py` —— 2FA 动态码本地算码

```bash
# 单个密钥算当前 6 位码
python totp_2fa.py JBSWY3DPEHPK3PXP

# 批量给 CSV 补一列「当前动态码」（自动寻找 2FA/密钥 列）
python totp_2fa.py batch cards.csv output.csv --col 2FA密钥
```

在线网页版（免安装）：https://www.zkmarz520.cc/p/outlook-2fa-gongju

### 2. `format_cards.py` —— 卡密一键整理成标准 CSV

```bash
python format_cards.py cards.txt output.csv
```

输出为带 UTF-8 BOM 的 CSV（Excel 双击直接打开不乱码），并在终端打印总条数、含 2FA 数量、含取件 Token 数量与各邮箱后缀分布。

## 货源与获取入口

脚本配套的邮箱账号（微软 Outlook/Hotmail、Gmail、Yahoo/AOL/GMX 等）可在 zk邮箱工作室选购，下单自动发卡密与取件信息：

- 官网：https://www.zkmarz520.cc
- 微软 Outlook/Hotmail：https://www.zkmarz520.cc/?c=goods_list&category_id=1
- Gmail：https://www.zkmarz520.cc/?c=goods_list&category_id=2
- 海外邮箱：https://www.zkmarz520.cc/?c=goods_list&category_id=9

## 使用指南（按取件方式）

不同取件方式在登录、改密、能否自动化上的限制不一样，配套说明放在这里：

- 三种取件方式区别（网页版 / API / 令牌）：https://www.zkmarz520.cc/p/weiruan-youxiang-goumai
- 令牌（OAuth）号怎么用、哪些操作会让令牌失效：https://www.zkmarz520.cc/p/weiruan-youxiang-lingpai
- 辅助邮箱怎么查、怎么改：https://www.zkmarz520.cc/p/outlook-fuzhu-youxiang
- 海外邮箱 POP / IMAP 客户端设置：https://www.zkmarz520.cc/p/haiwai-youxiang-pop-shezhi

> 取件地址与令牌均由卖家在订单卡密里提供，本仓库只负责读取，不保存任何凭证。
> 注意：带 2FA 账号卡密里自带的辅助邮箱通常是临时收码邮箱，**不要登录、不要改绑**，核对密码和 2FA 密钥即可。

## 批量采购与到货验收

如果是按批发拿 Outlook / Hotmail 号做项目，建议到货后先跑一遍抽检再投入使用：

- 邮箱批发规格与批量价格口径：https://www.zkmarz520.cc/p/youxiang-pifa
- Outlook 邮箱批发（后缀与套餐说明）：https://www.zkmarz520.cc/p/outlook-youxiang-pifa
- 微软辅助邮箱绑定与替换指南：https://www.zkmarz520.cc/p/weiruan-fuzhu-youxiang
- 本地 2FA 动态码与卡密整理小工具：https://www.zkmarz520.cc/p/outlook-2fa-gongju
- 图文版到货验收流程（分时段抽检、2FA 对时、辅助邮箱避坑）：https://zkmail-guide.blogspot.com/2026/12/blog-post_29.html

批量到货小建议：先按前、中、后三段各抽几个号（共约 15 个），间隔 20～30 秒去 [login.live.com](https://login.live.com) 登录核对；先确认电脑/VPS 时间同步再算 2FA 动态码；异常号保留报错截图与卡密原文一次性走售后。

## 在线版

这份对比指南的网页版可以直接分享给客户或同事：https://yanjie989-ui.github.io/mail-fetch-tool/

## 免责声明

- 本脚本仅用于读取你本人持有凭证的邮箱邮件，请在合规业务场景下使用。
- 账号稳定性以对应商品标题与卡密说明为准，脚本与货源方均不承诺防风控或包过特定项目。
- 凭证（密码、令牌、2FA 密钥）请本地妥善保存，`config.yaml` 已默认加入 `.gitignore`，请勿手动强制提交到公开仓库或外泄。
