#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""数据源适配层: 校验器从哪儿拿到"实际金钱", 以及怎么把期望值写回去。

- DemoSource   仅演示用, 模拟一局对局 (不需要游戏)
- FileSource   从 JSON 文件读 {"credits": 数值}, 回写时改这个文件
- MemorySource 从 Windows 进程内存读/写 4 字节数值 (需 rwkit.memory)
"""
from __future__ import annotations

import json
import os
import struct


class CreditSource:
    """实际金钱的来源接口。"""

    name = "base"

    def read(self):
        """返回当前实际金钱; 读不到返回 None。"""
        raise NotImplementedError

    def write(self, value):
        """把权威值写回去; 返回是否成功。默认不支持。"""
        return False

    def close(self):
        pass


class DemoSource(CreditSource):
    name = "demo"

    def __init__(self, profile):
        self.profile = profile
        self.value = float(profile.start_credits)
        self.rate = profile.income_rate

    def advance(self, dt):
        self.value += self.rate * float(dt)
        return self.value

    def spend(self, amount):
        self.value -= float(amount)
        return self.value

    def inject(self, amount):
        self.value += float(amount)
        return self.value

    def read(self):
        return self.value

    def write(self, value):
        self.value = float(value)
        return True


class FileSource(CreditSource):
    name = "file"

    def __init__(self, path):
        self.path = path

    def read(self):
        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return float(data["credits"])

    def write(self, value):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"credits": float(value), "corrected": True}, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
        return True


class MemorySource(CreditSource):
    name = "memory"

    def __init__(self, pid, addr, kind="int"):
        from .memory import Memory

        self._mem = Memory(int(pid))
        self._mem.kind = "float" if kind == "float" else "int"
        self.addr = int(addr)
        self.pid = int(pid)

    def read(self):
        data = self._mem.read(self.addr, 4)
        if not data or len(data) < 4:
            return None
        if self._mem.kind == "float":
            return struct.unpack("<f", data[:4])[0]
        return float(struct.unpack("<I", data[:4])[0])

    def write(self, value):
        self._mem.candidates = [self.addr]
        return bool(self._mem.write(value))

    def close(self):
        self._mem.close()
