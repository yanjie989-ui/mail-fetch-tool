#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mail-fetch-tool 取件与自测脚本（API 取件地址 + OAuth IMAP 令牌双模式）

用法：
  python fetch.py --self-check                     # 离线自检（无需 config.yaml、不访问网络）
  python fetch.py --inbox                          # 拉取收件箱（按 fetch_trash 配置可同时拉垃圾箱）
  python fetch.py --trash                          # 仅拉取垃圾箱
  python fetch.py --inbox --limit 20 --out r.json   # 指定条数并导出 JSON
"""
import argparse
import base64
import html
import imaplib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from email import policy
from email.message import Message

if sys.version_info < (3, 9):
    sys.stderr.write("需要 Python 3.9 或更高版本。\n")
    sys.exit(2)


# ---------------- 配置读取（优先 PyYAML，未安装时使用内置极简 YAML 解析器） ----------------

def _strip_comment(line: str) -> str:
    sq = dq = False
    for i, ch in enumerate(line):
        if ch == "'" and not dq:
            sq = not sq
        elif ch == '"' and not sq:
            dq = not dq
        elif ch == '#' and not sq and not dq and (i == 0 or line[i - 1] in ' \t'):
            return line[:i]
    return line


def _scalar(raw: str):
    s = raw.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        return s[1:-1]
    low = s.lower()
    if low in ('true', 'yes'):
        return True
    if low in ('false', 'no'):
        return False
    if low in ('null', 'none', '~', ''):
        return None
    if re.fullmatch(r'-?\d+', s):
        return int(s)
    if re.fullmatch(r'-?\d+\.\d+', s):
        return float(s)
    return s


def _mini_yaml(text: str) -> dict:
    lines = []
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith('#'):
            continue
        cleaned = _strip_comment(raw).rstrip()
        if cleaned.strip():
            lines.append(cleaned)

    def parse_block(idx, indent):
        out = {}
        while idx < len(lines):
            ln = lines[idx]
            cur_indent = len(ln) - len(ln.lstrip(' '))
            if cur_indent < indent:
                break
            if cur_indent > indent:
                idx += 1
                continue
            body = ln.strip()
            if ':' not in body:
                idx += 1
                continue
            key, val = body.split(':', 1)
            key = key.strip().strip('"\'')
            val = val.strip()
            idx += 1
            if val == '':
                if idx < len(lines) and (len(lines[idx]) - len(lines[idx].lstrip(' '))) > indent:
                    child, idx = parse_block(idx, len(lines[idx]) - len(lines[idx].lstrip(' ')))
                    out[key] = child
                else:
                    out[key] = None
            else:
                out[key] = _scalar(val)
        return out, idx

    result, _ = parse_block(0, 0)
    return result if isinstance(result, dict) else {}


def load_config(path: str) -> dict:
    if not path or not os.path.isfile(path):
        return {}
    with open(path, 'r', encoding='utf-8-sig') as f:
        text = f.read()
    try:
        import yaml  # type: ignore
        data = yaml.safe_load(text) or {}
    except ImportError:
        data = _mini_yaml(text)
    if not isinstance(data, dict):
        raise ValueError("config.yaml 顶层必须是键值对象（mapping）")
    return data


def plan_folders(want_inbox: bool, want_trash: bool, fetch_trash) -> list:
    """返回需要拉取的目录列表：['inbox'] 或包含 'trash'。"""
    folders = []
    if want_inbox and not want_trash:
        folders.append('inbox')
        if fetch_trash in (True, 'true', 'True', 1):
            folders.append('trash')
    elif want_trash and not want_inbox:
        folders.append('trash')
    else:
        folders.append('inbox')
        if fetch_trash in (True, 'true', 'True', 1):
            folders.append('trash')
    return folders


# ---------------- 通用结果规范化 ----------------

def _dig(obj, path):
    cur = obj
    for p in path:
        if not isinstance(cur, dict) or p not in cur:
            return None
        cur = cur[p]
    return cur


def normalize_messages(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            lines = [l.strip() for l in raw.splitlines() if l.strip()]
            return [{'id': str(i + 1), 'subject': l[:80], 'from': '', 'date': '', 'preview': l[:120], 'body': l} for i, l in enumerate(lines)]
    items = []
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict):
        code = raw.get('code', raw.get('status'))
        if code in (400, 401, 403, 404, 500, '400', '401', '403', '404', '500'):
            raise RuntimeError('取件接口返回错误: ' + str(raw.get('msg') or raw.get('message') or raw.get('error') or code))
        for key in ('data', 'items', 'emails', 'messages', 'list', 'result'):
            if key in raw and isinstance(raw[key], (list, dict)):
                sub = normalize_messages(raw[key])
                if sub or isinstance(raw[key], list):
                    return sub
        vals = list(raw.values())
        if vals and all(isinstance(v, dict) for v in vals) and 'subject' not in raw:
            items = vals
        else:
            items = [raw]
    out = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            out.append({'id': str(i + 1), 'subject': str(it)[:80], 'from': '', 'date': '', 'preview': str(it)[:120], 'body': str(it)})
            continue
        body = (it.get('body') if isinstance(it.get('body'), (str, dict)) else None)
        if body is None:
            for k in ('content', 'text', 'TextBody', 'Body'):
                if isinstance(it.get(k), (str, dict)):
                    body = it[k]
                    break
        if isinstance(body, dict):
            body = body.get('content') or body.get('value') or body.get('text') or ''
        body = html.unescape(re.sub(r'<[^>]+>', ' ', str(body or ''))) if body else ''
        body = re.sub(r'\s+', ' ', body).strip()
        subj = it.get('subject') or it.get('title') or it.get('Subj') or it.get('Subject') or '(无主题)'
        frm = it.get('from') or it.get('sender') or it.get('From') or it.get('FromEmail') or ''
        if isinstance(frm, dict):
            frm = _dig(frm, ['emailAddress', 'address']) or frm.get('address') or frm.get('email') or json.dumps(frm, ensure_ascii=False)
        dt = it.get('date') or it.get('receivedDateTime') or it.get('received') or it.get('time') or ''
        prev = it.get('bodyPreview') or it.get('preview') or body[:120]
        mid = it.get('id') or it.get('message_id') or it.get('uid') or str(i + 1)
        out.append({'id': str(mid), 'subject': str(subj), 'from': str(frm), 'date': str(dt), 'preview': str(prev)[:160], 'body': body})
    return out


# ---------------- API 取件模式 ----------------

def http_json_or_text(url: str, method: str = 'GET', data: dict | None = None, headers: dict | None = None, timeout: int = 25):
    body = None
    hdrs = {'User-Agent': 'mail-fetch-tool/1.0', 'Accept': 'application/json, text/plain, */*'}
    if headers:
        hdrs.update(headers)
    if data is not None:
        body = urllib.parse.urlencode(data).encode('utf-8')
        hdrs['Content-Type'] = 'application/x-www-form-urlencoded'
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            charset = resp.headers.get_content_charset() or 'utf-8'
            text = raw.decode(charset, errors='replace')
            return text
    except urllib.error.HTTPError as e:
        detail = e.read().decode('utf-8', errors='replace')[:300]
        raise RuntimeError(f'HTTP {e.code}: {detail}') from e


def fetch_api(cfg: dict, folder: str = 'inbox', extra_params: list | None = None, limit: int = 10):
    base = str(cfg.get('address') or '').strip()
    if not base.lower().startswith(('http://', 'https://')):
        raise ValueError('mode=api 时，address 必须是完整的 http(s) 取件接口地址')
    params = dict(cfg.get('api_params') or {})
    fmap = cfg.get('folder_map') or {}
    if 'folder' not in params:
        params['folder'] = fmap.get(folder, folder)
    for kv in (extra_params or []):
        if '=' in kv:
            k, v = kv.split('=', 1)
            params[k.strip()] = v.strip()
    sep = '&' if urllib.parse.urlsplit(base).query else '?'
    url = base + (sep + urllib.parse.urlencode(params) if params else '')
    headers = {}
    if cfg.get('api_key'):
        headers['Authorization'] = 'Bearer ' + str(cfg['api_key'])
    raw_text = http_json_or_text(url, method='GET', headers=headers, timeout=int(cfg.get('timeout', 25)))
    msgs = normalize_messages(raw_text)
    return msgs[:limit]


# ---------------- OAuth 令牌（XOAUTH2 IMAP）模式 ----------------

def get_access_token(cfg: dict) -> str:
    if cfg.get('access_token'):
        return str(cfg['access_token']).strip()
    refresh = str(cfg.get('refresh_token') or '').strip()
    if refresh:
        client_id = str(cfg.get('client_id') or '').strip()
        if not client_id:
            raise ValueError('使用 refresh_token 自动换令牌时，请在 config.yaml 配置 client_id')
        token_url = str(cfg.get('token_url') or 'https://login.microsoftonline.com/common/oauth2/v2.0/token')
        scope = str(cfg.get('scope') or 'https://outlook.office.com/IMAP.AccessAsUser.All offline_access')
        resp = http_json_or_text(token_url, method='POST', data={
            'client_id': client_id,
            'grant_type': 'refresh_token',
            'refresh_token': refresh,
            'scope': scope,
        }, timeout=25)
        try:
            j = json.loads(resp)
        except ValueError:
            raise RuntimeError('令牌接口返回非 JSON 内容: ' + resp[:200])
        if 'access_token' not in j:
            raise RuntimeError('刷新令牌失败: ' + str(j.get('error_description') or j.get('error') or resp[:200]))
        return j['access_token']
    addr = str(cfg.get('address') or '').strip()
    if not addr:
        raise ValueError('token 模式下请填写 address（access_token）或 refresh_token')
    return addr


def _extract_body(msg: Message) -> str:
    try:
        part = msg.get_body(preferencelist=('plain', 'html'))
        if part is not None:
            content = part.get_content()
            if isinstance(content, bytes):
                content = content.decode(part.get_content_charset() or 'utf-8', errors='replace')
            return str(content)
    except Exception:
        pass
    if msg.is_multipart():
        for p in msg.walk():
            ctype = p.get_content_type()
            if ctype in ('text/plain', 'text/html') and not p.get_content_disposition() == 'attachment':
                try:
                    payload = p.get_payload(decode=True)
                    if payload:
                        return payload.decode(p.get_content_charset() or 'utf-8', errors='replace')
                except Exception:
                    continue
        return ''
    try:
        payload = msg.get_payload(decode=True)
        return payload.decode(msg.get_content_charset() or 'utf-8', errors='replace') if payload else ''
    except Exception:
        return ''


def fetch_oauth_imap(cfg: dict, folder: str = 'inbox', limit: int = 10, mark_seen: bool = False):
    email_addr = str(cfg.get('email') or '').strip()
    if not email_addr:
        raise ValueError('token 模式需要在 config.yaml 填写 email（邮箱地址本身）用于 IMAP XOAUTH2 登录')
    token = get_access_token(cfg)
    host = str(cfg.get('imap_host') or 'outlook.office365.com')
    port = int(cfg.get('imap_port') or 993)
    mailbox = 'INBOX' if folder == 'inbox' else str(cfg.get('trash_folder') or 'Junk')
    imap = imaplib.IMAP4_SSL(host, port, timeout=25)
    try:
        auth_str = f'user={email_addr}\x01auth=Bearer {token}\x01\x01'
        imap.authenticate('XOAUTH2', lambda _: auth_str.encode('utf-8'))
        typ, _ = imap.select(mailbox, readonly=not mark_seen)
        if typ != 'OK':
            raise RuntimeError(f'无法打开邮箱目录 {mailbox}: {typ}')
        typ, data = imap.search(None, 'ALL')
        if typ != 'OK' or not data or not data[0]:
            return []
        nums = data[0].split()[-limit:]
        nums.reverse()
        results = []
        fetch_spec = '(RFC822)' if mark_seen else '(BODY.PEEK[])'
        for n in nums:
            typ, mdata = imap.fetch(n, fetch_spec)
            if typ != 'OK':
                continue
            raw_bytes = b''
            for part in mdata:
                if isinstance(part, tuple) and isinstance(part[1], (bytes, bytearray)):
                    raw_bytes += part[1]
            from email import message_from_bytes
            msg = message_from_bytes(raw_bytes, policy=policy.default)
            body_txt = _extract_body(msg)
            clean_body = re.sub(r'<[^>]+>', ' ', body_txt)
            clean_body = html.unescape(re.sub(r'\s+', ' ', clean_body)).strip()
            results.append({
                'id': n.decode() if isinstance(n, bytes) else str(n),
                'subject': str(msg.get('subject') or '(无主题)'),
                'from': str(msg.get('from') or ''),
                'date': str(msg.get('date') or ''),
                'preview': clean_body[:160],
                'body': clean_body,
            })
        return results
    finally:
        try:
            imap.logout()
        except Exception:
            pass


# ---------------- 离线自检 ----------------

def run_self_check(config_path: str) -> int:
    ok = True

    def check(name, cond, detail=''):
        nonlocal ok
        if cond:
            print(f'[PASS] {name}')
        else:
            ok = False
            print(f'[FAIL] {name} -> {detail}')

    check('Python >= 3.9', sys.version_info >= (3, 9), sys.version)

    try:
        from totp_2fa import totp
        v1 = totp('GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ', timestamp=59, digits=8)
        v2 = totp('GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ', timestamp=1111111109, digits=8)
        check('totp_2fa RFC6238 测试向量', v1 == '94287082' and v2 == '07081804', f'{v1}, {v2}')
    except Exception as e:
        check('totp_2fa RFC6238 测试向量', False, repr(e))

    try:
        from format_cards import parse_line
        r1 = parse_line('test01@outlook.com----Passw0rd!----JBSWY3DPEHPK3PXP----0123456789abcdef0123456789abcdef')
        r2 = parse_line('user2@hotmail.com, Pass123, JBSWY3DPEHPK3PXP')
        check('format_cards 多种分隔符解析',
              bool(r1 and r1['邮箱'] == 'test01@outlook.com' and r1['密码'] == 'Passw0rd!' and r1['2FA密钥'] == 'JBSWY3DPEHPK3PXP' and r1['取件Token或链接'])
              and bool(r2 and r2['邮箱'] == 'user2@hotmail.com' and r2['密码'] == 'Pass123'),
              repr((r1, r2)))
    except Exception as e:
        check('format_cards 多种分隔符解析', False, repr(e))

    sample_yaml = 'mode: api\naddress: "http://127.0.0.1:8000/emails"\nfetch_trash: false\nlimit: 5\napi_params:\n  email: demo@outlook.com\n'
    m_cfg = _mini_yaml(sample_yaml)
    check('内置 YAML 解析器',
          m_cfg.get('mode') == 'api' and m_cfg.get('address') == 'http://127.0.0.1:8000/emails'
          and m_cfg.get('fetch_trash') is False and m_cfg.get('limit') == 5
          and isinstance(m_cfg.get('api_params'), dict) and m_cfg['api_params'].get('email') == 'demo@outlook.com',
          repr(m_cfg))

    check('拉取计划（fetch_trash 开关）',
          plan_folders(True, False, True) == ['inbox', 'trash']
          and plan_folders(True, False, False) == ['inbox']
          and plan_folders(False, True, True) == ['trash'])

    try:
        sample_msgs = normalize_messages({'code': 200, 'data': [{'subject': 'Hi', 'from': {'emailAddress': {'address': 'a@b.com'}}, 'body': {'content': '<p>code 123456</p>'}}]})
        check('API 响应规范化（含嵌套 body/from）',
              len(sample_msgs) == 1 and sample_msgs[0]['from'] == 'a@b.com' and 'code 123456' in sample_msgs[0]['body'],
              repr(sample_msgs))
    except Exception as e:
        check('API 响应规范化', False, repr(e))

    here = os.path.dirname(os.path.abspath(__file__))
    ex_path = os.path.join(here, 'config.example.yaml')
    if os.path.isfile(ex_path):
        ex = load_config(ex_path)
        check('config.example.yaml 可被读取且 mode 合法', ex.get('mode') in ('api', 'token') and 'address' in ex, repr(ex))
    else:
        print('[INFO] 未找到同目录 config.example.yaml（跳过示例配置检查）')

    if os.path.isfile(config_path):
        try:
            c = load_config(config_path)
            valid_mode = c.get('mode') in ('api', 'token')
            check('本地 config.yaml 配置格式', valid_mode and bool(c.get('address') or c.get('refresh_token') or c.get('access_token')),
                  '请检查 mode 是否为 api/token，并填写 address/refresh_token')
        except Exception as e:
            check('本地 config.yaml 配置格式', False, repr(e))
    else:
        print('[INFO] 未创建本地 config.yaml，正式拉取前请复制 config.example.yaml 并填入凭证（不影响本次离线自检）')

    print('ALL SELF-CHECKS PASSED' if ok else 'SELF-CHECK FAILED')
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(description='邮箱 API / OAuth 令牌取件与自测脚本（zk邮箱工作室）')
    p.add_argument('--config', default='config.yaml', help='配置文件路径（默认 config.yaml）')
    p.add_argument('--self-check', action='store_true', help='运行纯离线自检，不访问网络')
    p.add_argument('--inbox', action='store_true', help='拉取收件箱（fetch_trash 为 true 时同时拉垃圾箱）')
    p.add_argument('--trash', action='store_true', help='仅拉取垃圾箱')
    p.add_argument('--limit', type=int, default=None, help='每个目录最多拉取邮件数（默认读 config limit=10）')
    p.add_argument('--mark-seen', action='store_true', help='拉取后将邮件标记为已读（默认只读不标记）')
    p.add_argument('--param', action='append', default=[], help='附加 API 查询参数，格式 key=value（可多次传入）')
    p.add_argument('--out', default='', help='将结果同时导出为 JSON 文件')
    args = p.parse_args(argv)

    if args.self_check:
        return run_self_check(args.config)

    cfg = load_config(args.config)
    if not cfg:
        print(f'[错误] 未找到配置文件 {args.config}，请先执行：cp config.example.yaml config.yaml 并填入凭证。', file=sys.stderr)
        return 2
    mode = str(cfg.get('mode') or 'api').lower()
    limit = args.limit if args.limit is not None else int(cfg.get('limit') or 10)
    mark_seen = bool(args.mark_seen or cfg.get('mark_seen', False))
    folders = plan_folders(args.inbox, args.trash, cfg.get('fetch_trash', True))

    all_rows = []
    for f in folders:
        try:
            if mode == 'token':
                rows = fetch_oauth_imap(cfg, folder=f, limit=limit, mark_seen=mark_seen)
            else:
                rows = fetch_api(cfg, folder=f, extra_params=args.param, limit=limit)
        except Exception as e:
            print(f'[错误] 拉取 {f} 失败: {e}', file=sys.stderr)
            return 1
        print(f'== {f.upper()} ({len(rows)} 封) ==')
        for i, r in enumerate(rows, 1):
            print(f'{i:>2}. [{r["date"]}] {r["from"]} | {r["subject"]}')
            if r.get('preview'):
                print(f'     {r["preview"]}')
        for r in rows:
            item = dict(r)
            item['folder'] = f
            all_rows.append(item)

    if args.out:
        with open(args.out, 'w', encoding='utf-8') as fp:
            json.dump(all_rows, fp, ensure_ascii=False, indent=2)
        print(f'已导出 JSON -> {args.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
