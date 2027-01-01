#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""状态快照: 读若干地址的数值, 生成摘要, 用来对比前后有没有意外变化。"""
from __future__ import annotations

import hashlib
import json
import struct
import time


def parse_field(text):
    """解析一行 "名称=地址:类型", 例如 "金钱=0x1A2B:int"。"""
    name, _, rest = str(text).partition("=")
    name = name.strip()
    if not name:
        raise ValueError("缺字段名: %s" % text)
    addr_text, _, kind = rest.partition(":")
    addr_text = addr_text.strip()
    if not addr_text:
        raise ValueError("缺地址: %s" % text)
    kind = (kind.strip().lower() or "int")
    if kind not in ("int", "float"):
        raise ValueError("类型只能是 int / float: %s" % text)
    return {"name": name, "addr": int(addr_text, 0), "kind": kind}


def capture(mem, fields):
    """fields: [{"name","addr","kind"}] -> {name: value | None}"""
    out = {}
    for f in fields:
        data = mem.read(int(f["addr"]), 4)
        if data is None or len(data) < 4:
            out[f["name"]] = None
        elif f.get("kind") == "float":
            out[f["name"]] = struct.unpack("<f", data[:4])[0]
        else:
            out[f["name"]] = struct.unpack("<I", data[:4])[0]
    return out


def digest(values):
    payload = json.dumps(values, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def diff(before, after):
    keys = sorted(set(before) | set(after))
    return {k: (before.get(k), after.get(k)) for k in keys if before.get(k) != after.get(k)}


def make_record(values):
    return {
        "t": time.strftime("%Y-%m-%d %H:%M:%S"),
        "digest": digest(values),
        "values": values,
    }


def save_snapshot(path, values):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(make_record(values), f, ensure_ascii=False, indent=2)


def load_snapshot(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)
