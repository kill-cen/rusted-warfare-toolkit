#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""铁锈战争 金钱权威计算 + 反外挂校验 (命令行入口)。

每 0.5 秒 (或 1 秒) 一轮:
  1) 用地图数据 + 事件把"应有金钱"算出来            (rwkit.economy)
  2) 拿到游戏里的实际金钱 (内存 / 文件 / 演示模拟)
  3) 对不上或者有异常跳变 -> 判定拒绝, 可选把期望值写回去

用法:
  python scripts/rw_money_guard.py --demo
  python scripts/rw_money_guard.py --demo --interval 1 --rounds 8
  python scripts/rw_money_guard.py --pid 12345 --addr 0x1A2B3C4 --interval 0.5 --fix
  python scripts/rw_money_guard.py --feed examples/credits_feed.json --interval 1
  python scripts/rw_money_guard.py --map examples/map_example.json --demo
"""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.adapters import FileSource, MemorySource  # noqa: E402
from rwkit.demo import run_demo  # noqa: E402
from rwkit.economy import load_profile, report_profile  # noqa: E402
from rwkit.events import EventFeed  # noqa: E402
from rwkit.guard import run_guard  # noqa: E402
from rwkit.report import ReportWriter  # noqa: E402

DEFAULT_MAP = os.path.join(ROOT, "examples", "map_example.json")


def main():
    ap = argparse.ArgumentParser(description="铁锈战争 金钱权威计算 + 反外挂校验")
    ap.add_argument("--map", default=DEFAULT_MAP, help="地图数据 JSON")
    ap.add_argument("--interval", type=float, default=None,
                    help="轮询间隔秒, 0.5 或 1; 默认用地图里的 tick_interval")
    ap.add_argument("--tolerance", type=float, default=5.0, help="允许偏差, 默认 5")
    ap.add_argument("--rounds", type=int, default=10, help="演示轮数 (默认 10)")
    ap.add_argument("--demo", action="store_true", help="演示模式 (不碰进程)")
    ap.add_argument("--pid", type=int, default=None, help="游戏进程 PID (配合 --addr)")
    ap.add_argument("--addr", type=lambda s: int(s, 0), default=None,
                    help="金钱所在地址, 如 0x1A2B3C4")
    ap.add_argument("--feed", default=None, help="从 JSON 文件读实际金钱")
    ap.add_argument("--fix", action="store_true", help="拒绝时把期望值写回去")
    ap.add_argument("--fix-after", type=int, default=1,
                    help="连续多少轮拒绝后才回写, 默认 1 (立刻回写)")
    ap.add_argument("--events", default=None,
                    help="事件流 JSONL: 每行 {type: spend|earn, amount: 数值, reason: ...}")
    ap.add_argument("--report", default=None, help="审计日志 JSONL 输出路径")
    ap.add_argument("--report-url", default=None, help="可选的 HTTP 上报地址 (POST JSON)")
    args = ap.parse_args()

    try:
        profile = load_profile(args.map)
    except Exception as exc:  # noqa: BLE001
        print("读地图数据失败: %s" % exc)
        sys.exit(1)

    writer = None
    if args.report or args.report_url:
        writer = ReportWriter(args.report, args.report_url)

    if not args.demo and (args.feed or (args.pid is not None and args.addr is not None)):
        print(report_profile(profile))
        if args.feed:
            source = FileSource(args.feed)
            print("数据源: 文件 %s" % args.feed)
        else:
            source = MemorySource(args.pid, args.addr, kind=profile.credit_type)
            print("数据源: 进程 %d 地址 0x%X%s" % (args.pid, args.addr, ", 拒绝时回写" if args.fix else ""))
        events = EventFeed(args.events) if args.events else None
        try:
            results = run_guard(
                profile,
                source,
                interval=args.interval,
                tolerance=args.tolerance,
                fix=args.fix,
                fix_after=args.fix_after,
                events=events,
                report=writer.write if writer else None,
            )
        except KeyboardInterrupt:
            print()
            print("已停止")
            return
        rejects = sum(1 for r in results if not r.verdict.ok)
        print("共 %d 轮, 拒绝 %d 轮" % (len(results), rejects))
        return

    rejects = run_demo(
        profile,
        interval=args.interval,
        rounds=args.rounds,
        tolerance=args.tolerance,
        report=writer.write if writer else None,
    )
    sys.exit(0 if rejects == 1 else 1)


if __name__ == "__main__":
    main()
