#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""铁锈战争 内存修改器 —— Windows 命令行版。

用法:
    python scripts/rw_cheat_cli.py
    python scripts/rw_cheat_cli.py --pid 12345
    python scripts/rw_cheat_cli.py --name java
    python scripts/rw_cheat_cli.py --list
    python scripts/rw_cheat_cli.py --selftest
"""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.memory import Memory, enum_processes, memory_selftest  # noqa: E402

HELP = """命令:
  scan   <数值>     第一次扫描, 找内存里等于该数值的位置
  next   <数值>     再次扫描, 只保留现在等于该数值的候选
  list              打印候选地址
  write  <数值>     把候选地址全部改成该数值
  freeze <数值>     每 0.1 秒锁写成该数值
  unfreeze          解除冻结
  kind   int|float  数值类型, 默认 int (32 位整数, 4 字节)
  pid    <数字>     换一个进程重新挂接
  help / q
提示: 先在游戏里看金钱数字 -> scan 这个数 -> 花点钱 -> next 新数, 循环到只剩几个。"""


def parse_num(text, kind):
    if text is None:
        raise ValueError("缺少数值, 例如 scan 5000")
    if kind == "float":
        return float(text)
    return int(text, 10)


def repl(mem):
    print("已挂接 PID %d  (%s)" % (mem.pid, mem.name))
    print("先切到游戏里看一眼金钱数字, 记下来; 输入 help 看命令。")
    while True:
        try:
            line = input("rw> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        parts = line.split()
        cmd = parts[0].lower()
        arg = parts[1] if len(parts) > 1 else None
        try:
            if cmd in ("q", "quit", "exit"):
                break
            if cmd == "help":
                print(HELP)
            elif cmd == "kind":
                if arg in ("int", "float"):
                    mem.kind = arg
                    print("数值类型 -> %s" % arg)
                else:
                    print("用法: kind int|float")
            elif cmd == "pid":
                if arg and arg.isdigit():
                    mem.close()
                    mem = Memory(int(arg))
                    print("已切换 -> PID %d (%s)" % (mem.pid, mem.name))
                else:
                    print("用法: pid <数字>")
            elif cmd == "scan":
                num = parse_num(arg, mem.kind)
                n, scanned = mem.scan(num)
                print("扫描 %.1f MB, 命中 %d 个地址" % (scanned / 1048576.0, n))
                for a in mem.candidates[:20]:
                    print("  0x%X" % a)
            elif cmd == "next":
                num = parse_num(arg, mem.kind)
                if not mem.candidates:
                    print("还没有候选地址, 先 scan")
                else:
                    n = mem.refine(num)
                    print("剩余候选 %d 个" % n)
                    for a in mem.candidates[:20]:
                        print("  0x%X" % a)
            elif cmd == "list":
                print("候选 %d 个" % len(mem.candidates))
                for a in mem.candidates[:50]:
                    print("  0x%X" % a)
            elif cmd == "write":
                num = parse_num(arg, mem.kind)
                if not mem.candidates:
                    print("还没有候选地址, 先 scan")
                else:
                    ok = mem.write(num)
                    print("已写入 %d / %d 个地址" % (ok, len(mem.candidates)))
            elif cmd == "freeze":
                num = parse_num(arg, mem.kind)
                if not mem.candidates:
                    print("还没有候选地址, 先 scan")
                else:
                    n = mem.start_freeze(num)
                    print("已冻结 %d 个地址, 值 = %s (unfreeze 解除)" % (n, arg))
            elif cmd == "unfreeze":
                mem.stop_freeze()
                print("已解除冻结")
            else:
                print("未知命令, 输入 help")
        except ValueError as exc:
            print("参数不对: %s" % exc)
        except OSError as exc:
            print("操作失败: %s" % exc)
    mem.close()


def main():
    ap = argparse.ArgumentParser(description="铁锈战争 (Rusted Warfare) 内存修改器")
    ap.add_argument("--pid", type=int, help="目标进程 PID")
    ap.add_argument("--name", default="rusted", help="进程名关键词, 默认 rusted")
    ap.add_argument("--list", action="store_true", help="列出所有进程")
    ap.add_argument("--selftest", action="store_true", help="在本进程内自检")
    args = ap.parse_args()

    if args.selftest:
        sys.exit(0 if memory_selftest() else 1)

    if args.list:
        procs = enum_processes()
        for pid, name in sorted(procs, key=lambda p: p[1].lower()):
            print("%6d  %s" % (pid, name))
        return

    pid = args.pid
    if pid is None:
        procs = enum_processes()
        key = args.name.lower()
        hits = [p for p in procs if key in p[1].lower()]
        if not hits and key == "rusted":
            hits = [p for p in procs if p[1].lower() in ("java.exe", "javaw.exe")]
        if not hits:
            print("没找到进程名包含 '%s' 的进程。用 --list 查看全部, 再 --pid 指定。" % args.name)
            sys.exit(1)
        pid = hits[0][0]
        print("自动选中进程: %6d  %s" % (pid, hits[0][1]))

    try:
        mem = Memory(pid)
    except OSError as exc:
        print("挂接失败: %s" % exc)
        sys.exit(1)

    try:
        repl(mem)
    finally:
        mem.close()


if __name__ == "__main__":
    main()
