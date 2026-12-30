#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
邮箱卡密格式整理与分类工具（纯标准库，Excel 可直接打开输出的 CSV）
作者 / 整理：zk邮箱工作室 (https://www.zkmarz520.cc)
"""
import csv
import re
import sys
from collections import Counter

TOKEN_RE = re.compile(r"(?:^|[/=?\s])([a-f0-9]{32})(?:$|[/?&\s])", re.I)
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def parse_line(line: str) -> dict | None:
    line = line.strip()
    if not line or "@" not in line:
        return None
    parts = [p.strip() for p in re.split(r"----|---|\t|\||,", line) if p.strip()]
    email_idx = next((i for i, p in enumerate(parts) if EMAIL_RE.match(p)), 0)
    email = parts[email_idx]
    rest = parts[:email_idx] + parts[email_idx + 1:]
    password = rest[0] if rest else ""
    secret = ""
    token = ""
    extra = []
    for p in rest[1:]:
        if re.fullmatch(r"[A-Za-z2-7]{16,64}", p.upper().replace(" ", "")) and not secret:
            secret = p
        elif TOKEN_RE.search(" " + p + " ") and not token:
            token = p
        else:
            extra.append(p)
    return {"邮箱": email, "密码": password, "2FA密钥": secret, "取件Token或链接": token, "附加信息": " | ".join(extra)}


def main():
    if len(sys.argv) < 3:
        print("用法：python format_cards.py <卡密.txt> <输出.csv>")
        return
    with open(sys.argv[1], "r", encoding="utf-8-sig", errors="ignore") as f:
        rows = [r for r in (parse_line(l) for l in f) if r]
    with open(sys.argv[2], "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["邮箱", "密码", "2FA密钥", "取件Token或链接", "附加信息"])
        w.writeheader()
        w.writerows(rows)
    suffixes = Counter(r["邮箱"].split("@")[-1].lower() for r in rows)
    n_2fa = sum(1 for r in rows if r["2FA密钥"])
    n_token = sum(1 for r in rows if r["取件Token或链接"])
    print(f"共整理 {len(rows)} 条 -> {sys.argv[2]}")
    print(f"含2FA密钥: {n_2fa} 条 | 含取件Token/链接: {n_token} 条")
    for s, c in suffixes.most_common():
        print(f"  @{s}: {c}")


if __name__ == "__main__":
    main()
