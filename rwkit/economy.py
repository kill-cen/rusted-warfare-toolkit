#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""铁锈战争 金钱权威计算 (账本) 模块。

思路: 不再信任"内存里那个数字", 而是按地图数据和事件重新把它算出来:

    期望金钱(t) = 初始资金 + Σ(每秒收入 * 经过秒数) - Σ(建造花费) + Σ(事件入账)

每一轮 (默认 0.5 秒, 可设 1 秒) 用期望值核对实际数字;
对不上、或出现不合理的跳变就判 "拒绝", 并可用期望值覆盖回去。

模块只做数学, 不碰进程; 读进程的适配器在 rwkit.adapters。
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

# 地图 JSON 里会被算进去的数值字段
USED_KEYS = {"start_credits", "cap", "rate_each", "count", "tick_interval"}


# ------------------------------------------------------------ 地图数字提取
def extract_numbers(obj, path="$", key=None, out=None):
    """递归把地图配置里的每一个数字都拎出来, 标注它是否参与计算。"""
    if out is None:
        out = []
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        used = (key in USED_KEYS) or ("unit_costs" in path)
        out.append({"path": path, "key": key, "value": obj, "used": bool(used)})
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            extract_numbers(v, "%s.%s" % (path, k), k, out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            extract_numbers(v, "%s[%d]" % (path, i), key, out)
    return out


# ------------------------------------------------------------ 地图档案
@dataclass
class MapProfile:
    raw: dict
    path: str = ""
    numbers: list = field(default_factory=list)

    @property
    def name(self):
        return str(self.raw.get("name", "未命名地图"))

    @property
    def start_credits(self):
        return float(self.raw.get("start_credits", 0))

    @property
    def cap(self):
        return float(self.raw.get("cap", 0) or 0)

    @property
    def credit_type(self):
        t = str(self.raw.get("credit_type", "int")).lower()
        return "float" if t == "float" else "int"

    @property
    def tick_interval(self):
        return float(self.raw.get("tick_interval", 0.5))

    @property
    def income_sources(self):
        return list(self.raw.get("income_sources", []))

    @property
    def unit_costs(self):
        return {str(k): float(v) for k, v in dict(self.raw.get("unit_costs", {})).items()}

    @property
    def income_rate(self):
        total = 0.0
        for s in self.income_sources:
            if not isinstance(s, dict):
                continue
            if s.get("active", True):
                total += float(s.get("rate_each", 0)) * float(s.get("count", 1))
        return total

    def used_numbers(self):
        return [n for n in self.numbers if n["used"]]

    def unused_numbers(self):
        return [n for n in self.numbers if not n["used"]]


def load_profile(path):
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return MapProfile(raw=raw, path=path, numbers=extract_numbers(raw))


def quantize(profile, value):
    """按显示类型把数值规整成整数或 2 位小数。"""
    if profile.credit_type == "int":
        return float(int(round(float(value))))
    return round(float(value), 2)


def report_profile(profile):
    """打印: 地图里一共多少个数字, 其中多少个参与计算。"""
    nums = profile.numbers
    used = profile.used_numbers()
    lines = [
        "地图: %s" % profile.name,
        "从地图里提取到 %d 个数字, 其中 %d 个参与计算, %d 个不参与"
        % (len(nums), len(used), len(nums) - len(used)),
        "参与计算:",
    ]
    for n in used:
        lines.append("  %s = %s" % (n["path"], n["value"]))
    if profile.unused_numbers():
        lines.append("不参与计算(说明/其他字段):")
        for n in profile.unused_numbers():
            lines.append("  %s = %s" % (n["path"], n["value"]))
    lines.append(
        "每秒总收入 = %.3f, 初始资金 = %s, 上限 = %s, 间隔 = %.2fs, 类型 = %s"
        % (
            profile.income_rate,
            profile.start_credits,
            profile.cap,
            profile.tick_interval,
            profile.credit_type,
        )
    )
    return "\n".join(lines)


# ------------------------------------------------------------ 账本
@dataclass
class LedgerEvent:
    t: float
    delta: float
    reason: str


class EconomyLedger:
    def __init__(self, profile, now=None):
        self.profile = profile
        self.credits = float(profile.start_credits)
        self.last_time = time.monotonic() if now is None else float(now)
        self.events = []

    def tick(self, now=None):
        now = time.monotonic() if now is None else float(now)
        dt = max(0.0, now - self.last_time)
        self.credits += self.profile.income_rate * dt
        cap = self.profile.cap
        if cap:
            self.credits = min(self.credits, cap)
        self.last_time = now
        return self.credits

    def spend(self, amount, reason="建造消耗"):
        amount = float(amount)
        if amount < 0:
            raise ValueError("spend 需要正数")
        self.credits -= amount
        self.events.append(LedgerEvent(time.monotonic(), -amount, reason))
        return self.credits

    def earn(self, amount, reason="事件入账"):
        amount = float(amount)
        if amount < 0:
            raise ValueError("earn 需要正数")
        self.credits += amount
        self.events.append(LedgerEvent(time.monotonic(), amount, reason))
        return self.credits

    def expected_display(self):
        value = self.credits
        cap = self.profile.cap
        if cap:
            value = min(value, cap)
        return quantize(self.profile, value)


# ------------------------------------------------------------ 校验
@dataclass
class Verdict:
    ok: bool
    expected: float
    actual: float
    drift: float
    reason: str = ""


class MoneyValidator:
    def __init__(self, profile, ledger, tolerance_abs=3.0, tolerance_ratio=0.0):
        self.profile = profile
        self.ledger = ledger
        self.tolerance_abs = float(tolerance_abs)
        self.tolerance_ratio = float(tolerance_ratio)

    def tolerance(self, dt=None):
        """允许的偏差 = 固定容差 + 这一轮最多能合法涨出来的钱 (+ 可选的余额比例)。"""
        tol = self.tolerance_abs
        if dt:
            tol += self.profile.income_rate * float(dt)
        if self.tolerance_ratio:
            tol += abs(self.ledger.expected_display()) * self.tolerance_ratio
        return tol

    def check(self, actual, dt=None):
        expected = self.ledger.expected_display()
        actual = float(actual)
        drift = actual - expected

        if actual < 0:
            return Verdict(False, expected, actual, drift, "金钱为负数")
        cap = self.profile.cap
        if cap and actual > cap:
            return Verdict(False, expected, actual, drift, "超过地图上限 %.0f" % cap)

        tol = self.tolerance(dt)
        if drift > tol:
            return Verdict(
                False, expected, actual, drift,
                "异常入账: 比账本多 %.2f (容差 %.2f)" % (drift, tol),
            )
        if drift < -tol:
            return Verdict(
                False, expected, actual, drift,
                "异常扣款: 比账本少 %.2f (容差 %.2f)" % (-drift, tol),
            )
        return Verdict(True, expected, actual, drift, "")
