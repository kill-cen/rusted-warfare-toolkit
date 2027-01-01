#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""轮询校验循环: 每 interval 秒核对一次实际金钱, 不合理就拒绝 / 回写。

特点:
- 容差按"这一轮最多能合法涨多少"算 (收入 × 间隔 + 固定容差), 不按余额比例。
- 支持事件流 (--events): 建造/出售事件会同步进账本。
- 读取失败不会打断循环, 连续 max_errors 次才停。
- fix_after: 连续 N 轮都判定拒绝才回写, 降低误报代价。
- clock 可以注入: 传游戏 tick 时间进来, 游戏暂停时账本就不动。
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from .economy import EconomyLedger, MoneyValidator, quantize


@dataclass
class RoundResult:
    index: int
    verdict: object
    corrected: bool = False


def format_verdict(idx, v):
    tag = "通过" if v.ok else "拒绝"
    return (
        "第 %3d 轮 | 期望 %12.2f | 实际 %12.2f | 偏差 %+12.2f | %s %s"
        % (idx, v.expected, v.actual, v.drift, tag, v.reason)
    )


def apply_events(ledger, events):
    """把一批事件 (dict 列表) 应用到账本上。"""
    for ev in events:
        if not isinstance(ev, dict):
            continue
        kind = str(ev.get("type", "")).lower()
        try:
            amount = float(ev.get("amount", 0) or 0)
        except (TypeError, ValueError):
            continue
        if amount <= 0:
            continue
        reason = str(ev.get("reason", kind))
        if kind == "spend":
            ledger.spend(amount, reason)
        elif kind == "earn":
            ledger.earn(amount, reason)


def run_guard(
    profile,
    source,
    *,
    interval=None,
    tolerance=5.0,
    fix=False,
    fix_after=1,
    events=None,
    max_rounds=None,
    max_errors=5,
    stop_event=None,
    report=None,
    echo=print,
    clock=time.monotonic,
    sleep=time.sleep,
):
    """跑校验循环, 返回每一轮的结果列表。

    profile      MapProfile
    source       CreditSource 实例 (FileSource / MemorySource / ...)
    interval     轮询间隔秒, 默认取地图档案里的 tick_interval
    tolerance    固定容差, 默认 5
    fix          判定拒绝时是否把期望值写回 source
    fix_after    连续多少轮拒绝后才写回, 默认 1
    events       事件源 (如 EventFeed), 提供 poll() -> [dict]
    max_rounds   最多跑多少轮, None 表示一直跑
    max_errors   连续读取失败多少次后停止
    stop_event   threading.Event, set() 后优雅退出
    report       回调, 每轮收到一个 dict 记录 (写日志/上报用)
    clock        时钟函数, 默认 time.monotonic; 可注入游戏 tick 时间
    """
    interval = float(interval or profile.tick_interval)
    ledger = EconomyLedger(profile, now=clock())
    validator = MoneyValidator(profile, ledger, tolerance_abs=tolerance)
    results = []
    idx = 0
    reject_streak = 0
    read_errors = 0

    try:
        while max_rounds is None or idx < max_rounds:
            if stop_event is not None and stop_event.is_set():
                echo("已停止")
                break
            sleep(interval)
            if stop_event is not None and stop_event.is_set():
                echo("已停止")
                break
            idx += 1
            now = clock()
            dt = max(0.0, now - ledger.last_time)
            ledger.tick(now)

            if events is not None:
                try:
                    apply_events(ledger, events.poll())
                except Exception as exc:  # noqa: BLE001
                    echo("读事件失败: %s" % exc)

            try:
                actual = source.read()
            except Exception as exc:  # noqa: BLE001
                read_errors += 1
                echo("读取实际金钱出错: %s (连续 %d 次)" % (exc, read_errors))
                if read_errors >= max_errors:
                    echo("连续 %d 次读取失败, 停止" % read_errors)
                    break
                continue
            read_errors = 0

            if actual is None:
                echo("读取实际金钱失败 (进程可能已退出, 或文件读不到)")
                break

            v = validator.check(quantize(profile, actual), dt=dt)
            corrected = False
            if v.ok:
                reject_streak = 0
            else:
                reject_streak += 1
                if fix and reject_streak >= max(1, int(fix_after)):
                    corrected = bool(source.write(v.expected))
                    if corrected:
                        reject_streak = 0

            results.append(RoundResult(idx, v, corrected))
            echo(format_verdict(idx, v))
            if corrected:
                echo("         -> 已回写期望值 %.2f" % v.expected)

            if report is not None:
                try:
                    report(
                        {
                            "index": idx,
                            "expected": v.expected,
                            "actual": v.actual,
                            "drift": v.drift,
                            "ok": v.ok,
                            "reason": v.reason,
                            "corrected": corrected,
                        }
                    )
                except Exception as exc:  # noqa: BLE001
                    echo("写日志失败: %s" % exc)
    finally:
        source.close()
    return results
