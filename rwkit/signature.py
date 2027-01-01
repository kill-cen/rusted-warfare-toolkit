#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""特征码解析与匹配 (纯 Python, 不依赖内存模块)。

特征码写法:
    "48 8B 05 ?? ?? ?? ??"      问号表示任意字节, 也可以用 "?"
    "0x48,0x8b,0x05,??"         逗号 / 0x 前缀都认
"""
from __future__ import annotations


def parse_pattern(text):
    """把特征码字符串解析成 (字节串, 掩码)。掩码 1 = 需要匹配, 0 = 通配。"""
    tokens = str(text).replace(",", " ").split()
    if not tokens:
        raise ValueError("空的特征码")
    data = bytearray()
    mask = bytearray()
    for tok in tokens:
        if tok in ("?", "??"):
            data.append(0)
            mask.append(0)
            continue
        t = tok[2:] if tok.lower().startswith("0x") else tok
        if len(t) == 1:
            t = "0" + t
        if len(t) != 2:
            raise ValueError("不认识的字节: %s" % tok)
        try:
            value = int(t, 16)
        except ValueError:
            raise ValueError("不认识的字节: %s" % tok)
        data.append(value)
        mask.append(1)
    return bytes(data), bytes(mask)


def scan_bytes(data, pat, mask):
    """返回 data 里所有匹配位置的偏移。"""
    n = len(pat)
    limit = len(data) - n
    if limit < 0 or n == 0:
        return []
    anchor = next((i for i, m in enumerate(mask) if m), None)
    if anchor is None:
        return list(range(limit + 1))

    hits = []
    needle = bytes([pat[anchor]])
    pos = data.find(needle, anchor)
    while pos != -1:
        start = pos - anchor
        if 0 <= start <= limit:
            ok = True
            for k in range(n):
                if mask[k] and data[start + k] != pat[k]:
                    ok = False
                    break
            if ok:
                hits.append(start)
        pos = data.find(needle, pos + 1)
    return hits
