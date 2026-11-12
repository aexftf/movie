#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""查 .cn 域名的 whois 状态，判断是否还能赎回。
用法: python whois-check.py <域名> [<域名> ...]
"""
import socket
import sys

WHOIS_SERVER = "whois.cnnic.cn"
PORT = 43


def query(domain: str) -> str:
    try:
        s = socket.create_connection((WHOIS_SERVER, PORT), timeout=20)
    except Exception as e:
        return f"[连接 {WHOIS_SERVER}:{PORT} 失败] {e}"
    try:
        s.sendall((domain + "\r\n").encode("utf-8"))
        chunks = []
        while True:
            data = s.recv(4096)
            if not data:
                break
            chunks.append(data)
        raw = b"".join(chunks)
    except Exception as e:
        return f"[查询出错] {e}"
    finally:
        s.close()

    for enc in ("utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return repr(raw)


# 只挑关键字段，输出更清爽
KEYS = (
    "Domain Name",
    "Registrant",
    "Registration Time",
    "Expiration Time",
    "Domain Status",
    "Registrar",
    "Sponsoring Registrar",
    "Name Server",
    "DNS",
)


def main():
    for d in sys.argv[1:]:
        print("=" * 68)
        print(f"WHOIS: {d}")
        print("=" * 68)
        text = query(d)
        if text.startswith("["):
            print(text)
            continue
        hit = False
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if any(line.lower().startswith(k.lower()) for k in KEYS):
                print("  " + line)
                hit = True
        if not hit:
            print("  (未匹配到关键字段，原始输出如下)")
            print(text[:1500])
        print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    main()
