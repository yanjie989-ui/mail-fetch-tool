#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
2FA 动态码生成器（RFC 6238 TOTP，纯标准库零依赖，完全本地离线计算）
作者 / 整理：zk邮箱工作室 (https://www.zkmarz520.cc)
"""
import base64
import csv
import hashlib
import hmac
import struct
import sys
import time


def clean_secret(raw: str) -> bytes:
    s = raw.upper().replace(" ", "").replace("-", "").strip()
    pad = (8 - len(s) % 8) % 8
    return base64.b32decode(s + "=" * pad)


def totp(secret: str, timestamp: float | None = None, digits: int = 6) -> str:
    if timestamp is None:
        timestamp = time.time()
    key = clean_secret(secret)
    counter = int(timestamp // 30)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code_int = (
        ((digest[offset] & 0x7F) << 24)
        | (digest[offset + 1] << 16)
        | (digest[offset + 2] << 8)
        | digest[offset + 3]
    ) % (10 ** digits)
    return str(code_int).zfill(digits)


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        print("用法：")
        print("  单个计算:  python totp_2fa.py <2FA密钥>")
        print("  批量处理:  python totp_2fa.py batch <输入csv> <输出csv> --col 密钥列名")
        return
    if args[0] == "batch":
        in_path, out_path = args[1], args[2]
        col = args[4] if len(args) > 4 and args[3] == "--col" else "2fa"
        with open(in_path, "r", encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        if rows and col not in rows[0]:
            col = next((k for k in rows[0] if k and ("2fa" in k.lower() or "密钥" in k)), list(rows[0].keys())[2])
        for r in rows:
            sec = (r.get(col) or "").strip()
            try:
                r["当前动态码"] = totp(sec) if sec else ""
            except Exception:
                r["当前动态码"] = "密钥无效"
        fields = list(rows[0].keys()) if rows else [col, "当前动态码"]
        with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print(f"已处理 {len(rows)} 行 -> {out_path}")
    else:
        print(totp(args[0]))


if __name__ == "__main__":
    main()
