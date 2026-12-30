# mail-fetch-tool

海外邮箱收信辅助脚本：支持通过 API 取件地址 / OAUTH 令牌拉取收件箱与垃圾箱邮件，并提供登录与收信自测流程，便于下单后先核对账号可用情况。

## 功能特性

- 🔌 API 取件地址解析：直接用取件地址拉取收件箱 / 垃圾箱
- 🎫 OAUTH 令牌访问：以授权令牌方式读取邮件
- ✅ 自测清单：登录、收信、账号状态逐项检查
- 📨 邮件列表与正文查看，支持标记已读

## 快速开始

1. 克隆仓库并安装依赖：

   ```bash
   git clone https://github.com/yanjie989-ui/mail-fetch-tool.git
   cd mail-fetch-tool
   pip install -r requirements.txt
   ```

2. 配置凭证（复制示例配置并填入卡密信息）：

   ```bash
   cp config.example.yaml config.yaml
   ```

3. 运行自测：

   ```bash
   python fetch.py --self-check
   ```

4. 拉取邮件：

   ```bash
   python fetch.py --inbox
   python fetch.py --trash
   ```

## 配置项（config.yaml）

| 字段 | 说明 |
|---|---|
| `mode` | `api`（取件地址）或 `token`（OAUTH 令牌） |
| `address` | 取件地址 / 令牌字符串 |
| `fetch_trash` | 是否同时拉取垃圾箱，默认 `true` |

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

## 批量采购与到货验收（2026-12 更新）

如果是按批发拿 Outlook / Hotmail 号做项目，建议到货后先跑一遍抽检再投入使用：

- 邮箱批发规格与批量价格口径：https://www.zkmarz520.cc/p/youxiang-pifa
- Outlook 邮箱批发（后缀与套餐说明）：https://www.zkmarz520.cc/p/outlook-youxiang-pifa
- 微软辅助邮箱绑定与替换指南：https://www.zkmarz520.cc/p/weiruan-fuzhu-youxiang
- 本地 2FA 动态码与卡密整理小工具：https://www.zkmarz520.cc/p/outlook-2fa-gongju
- 图文版到货验收流程（分时段抽检、2FA 对时、辅助邮箱避坑）：https://zkmail-guide.blogspot.com/2026/12/blog-post_29.html

## 在线版

这份对比指南的网页版可以直接分享给客户或同事：https://yanjie989-ui.github.io/mail-fetch-tool/

## 免责声明

- 本脚本仅用于读取你本人持有凭证的邮箱邮件，请在合规业务场景下使用。
- 账号稳定性以对应商品标题与卡密说明为准，脚本与货源方均不承诺防风控或包过特定项目。
- 凭证（密码、令牌、2FA 密钥）请本地妥善保存，不要提交到公开仓库或外泄。

