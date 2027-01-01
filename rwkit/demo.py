#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""演示场景: 不接游戏, 用 DemoSource 模拟一局对局, 检验账本能不能抓到作弊。

和真实校验的区别只在数据源: 这里 source 是 DemoSource, 其余逻辑 (账本、校验器) 完全一样。
"""
from __future__ import annotations

import time

from .adapters import DemoSource
from .economy import EconomyLedger, MoneyValidator, quantize, report_profile
from .guard import format_verdict


def run_demo(
    profile,
    *,
    interval=None,
    rounds=10,
    tolerance=5.0,
    buy_round=3,
    cheat_round=6,
    cheat_amount=99999.0,
    report=None,
    echo=print,
    clock=time.monotonic,
    sleep=time.sleep,
):
    """返回被拒绝的轮数。正常情况应当正好是 1 (第 cheat_round 轮)。"""
    interval = float(interval or profile.tick_interval)
    ledger = EconomyLedger(profile, now=clock())
    validator = MoneyValidator(profile, ledger, tolerance_abs=tolerance)
    source = DemoSource(profile)
    cost = next(iter(profile.unit_costs.values()), 0.0)
    rejects = 0

    echo(report_profile(profile))
    echo(
        "演示: 每 %.2fs 一轮, 共 %d 轮; 第 %d 轮正常建造, 第 %d 轮注入 +%.0f"
        % (interval, rounds, buy_round, cheat_round, cheat_amount)
    )

    for idx in range(1, rounds + 1):
        sleep(interval)
        now = clock()
        dt = now - ledger.last_time
        ledger.tick(now)
        source.advance(dt)

        if idx == buy_round and cost:
            ledger.spend(cost, "建造单位")
            source.spend(cost)
            echo("  [事件] 正常建造, 花费 %.0f" % cost)

        if idx == cheat_round:
            source.inject(cheat_amount)
            echo("  [作弊] 注入 +%.0f" % cheat_amount)

        actual = quantize(profile, source.read())
        v = validator.check(actual)
        echo(format_verdict(idx, v))

        if not v.ok:
            rejects += 1
            source.write(v.expected)
            echo("         -> 拒绝, 已把游戏值拉回账本的 %.2f" % v.expected)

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
                        "corrected": not v.ok,
                    }
                )
            except Exception as exc:  # noqa: BLE001
                echo("写日志失败: %s" % exc)

    echo("演示结束: %d 轮里拒绝 %d 轮" % (rounds, rejects))
    return rejects
