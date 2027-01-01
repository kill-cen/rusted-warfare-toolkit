#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""事件流 (JSONL): 把建造 / 出售这类会改变金钱的事件喂给账本。

文件格式, 一行一个 JSON:
    {"type": "spend", "amount": 500, "reason": "建造者"}
    {"type": "earn", "amount": 120, "reason": "出售"}

只读取新追加的行; 末尾还没写完 (没有换行符) 的那一行会等到下一轮再读。
"""
from __future__ import annotations

import json
import os


class EventFeed:
    def __init__(self, path):
        self.path = path
        self.consumed = 0

    def poll(self):
        if not os.path.exists(self.path):
            return []
        with open(self.path, "r", encoding="utf-8") as f:
            raw = f.read()
        lines = raw.split("\n")
        tail = lines.pop()  # 最后一段没有换行符, 可能还没写完, 留着下次读
        fresh = lines[self.consumed:]
        self.consumed = len(lines)
        out = []
        for line in fresh:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                out.append(obj)
        return out
