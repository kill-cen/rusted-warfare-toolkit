#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""代码段完整性校验: 给模块算 SHA256 基线, 之后逐轮比对。

只有 Memory 的 read 接口被用到 (read(addr, size) -> bytes | None),
所以测试里可以用假的内存对象。
"""
from __future__ import annotations

import hashlib
import json
import time

UNREADABLE_MARK = b"<unreadable>"


def hash_region(mem, base, size, chunk=1 << 20):
    """对一段内存算 SHA256; 读不到的页用固定标记代替。"""
    h = hashlib.sha256()
    off = 0
    while off < size:
        n = min(chunk, size - off)
        data = mem.read(base + off, n)
        if data is None:
            page = 0x1000
            p = 0
            while p < n:
                m = min(page, n - p)
                d = mem.read(base + off + p, m)
                h.update(d if d is not None else UNREADABLE_MARK)
                p += m
        else:
            h.update(data)
        off += n
    return h.hexdigest()


def build_baseline(mem, names=None):
    """给进程里所有模块 (或指定模块) 算哈希。names 为小写模块名集合。"""
    from .memory import enum_modules

    wanted = {n.lower() for n in names} if names else None
    modules = {}
    for m in enum_modules(mem.pid):
        if m["size"] <= 0:
            continue
        key = m["name"].lower()
        if wanted is not None and key not in wanted:
            continue
        modules[key] = {
            "hash": hash_region(mem, m["base"], m["size"]),
            "size": m["size"],
            "base": m["base"],
        }
    return {"created": time.strftime("%Y-%m-%d %H:%M:%S"), "modules": modules}


def save_baseline(path, baseline):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(baseline, f, ensure_ascii=False, indent=2)


def load_baseline(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def verify_baseline(mem, baseline, modules=None):
    """返回 [{"name", "ok", "reason"}, ...]。modules 可注入, 方便测试。"""
    from .memory import enum_modules

    if modules is None:
        modules = enum_modules(mem.pid)
    by_name = {m["name"].lower(): m for m in modules}
    out = []
    for name, rec in baseline.get("modules", {}).items():
        m = by_name.get(name.lower())
        if m is None:
            out.append({"name": name, "ok": False, "reason": "模块不在进程里"})
            continue
        digest = hash_region(mem, m["base"], m["size"])
        ok = digest == rec.get("hash")
        out.append({"name": name, "ok": ok, "reason": "" if ok else "哈希不一致"})
    return out
