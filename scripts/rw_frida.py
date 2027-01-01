#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""铁锈战争 (Rusted Warfare) Android 内存修改器 —— Frida 驱动。

依赖:  pip install frida frida-tools
设备:  adb 可用, 手机/模拟器 (LD, MuMu, 雷电) 打开调试或 frida-server。

用法:
    python scripts/rw_frida.py                 # 启动游戏并挂接
    python scripts/rw_frida.py --attach        # 挂接已经在运行的游戏
    python scripts/rw_frida.py --package=com.corrodinggames.rts
"""
from __future__ import annotations

import os
import sys

try:
    import frida
except ImportError:
    print("缺少 frida, 先执行: pip install frida frida-tools")
    sys.exit(1)

HERE = os.path.dirname(os.path.abspath(__file__))
JS_FILE = os.path.join(HERE, "rw_android.js")
PACKAGE = "com.corrodinggames.rts"

HELP = """命令:
  scan <数值>    首次扫描
  next <数值>    按当前数值过滤候选
  list           打印候选地址
  write <数值>   写入候选
  freeze <数值>  每 0.1 秒锁写
  unfreeze       解除冻结
  kind int|float 数值类型
  q              退出"""


def parse_num(text, kind):
    if text is None:
        raise ValueError("缺少数值")
    return float(text) if kind == "float" else int(text, 10)


def main():
    package = PACKAGE
    spawn = True
    for a in sys.argv[1:]:
        if a == "--attach":
            spawn = False
        elif a.startswith("--package="):
            package = a.split("=", 1)[1]

    with open(JS_FILE, "r", encoding="utf-8") as f:
        js = f.read()

    try:
        device = frida.get_usb_device(timeout=10)
    except Exception as exc:  # noqa: BLE001
        print("连接设备失败: %s" % exc)
        print("检查 adb devices、模拟器调试端口, 或先 adb forward 到 frida-server")
        sys.exit(1)

    try:
        if spawn:
            pid = device.spawn([package])
            session = device.attach(pid)
        else:
            pid = None
            session = device.attach(package)
    except Exception as exc:  # noqa: BLE001
        print("附加进程失败: %s" % exc)
        sys.exit(1)

    script = session.create_script(js)
    script.load()
    if spawn:
        device.resume(pid)

    api = script.exports_sync
    kind = "int"
    print("已连接 %s; 进入对局看到金钱数字后 scan 它。" % package)
    print("输入 help 看命令。")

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
                    kind = arg
                    print("数值类型 -> %s" % kind)
                else:
                    print("用法: kind int|float")
            elif cmd == "scan":
                num = parse_num(arg, kind)
                n = api.scan(num, kind)
                print("候选 %d 个" % n)
                for a in api.addresses(20):
                    print("  " + a)
            elif cmd == "next":
                num = parse_num(arg, kind)
                n = api.refine(num, kind)
                print("剩余候选 %d 个" % n)
                for a in api.addresses(20):
                    print("  " + a)
            elif cmd == "list":
                for a in api.addresses(50):
                    print("  " + a)
            elif cmd == "write":
                num = parse_num(arg, kind)
                n = api.write(num, kind)
                print("已写入 %d 个地址" % n)
            elif cmd == "freeze":
                num = parse_num(arg, kind)
                n = api.freeze(num, kind)
                print("已冻结 %d 个地址" % n)
            elif cmd == "unfreeze":
                api.unfreeze()
                print("已解除冻结")
            else:
                print("未知命令, 输入 help")
        except ValueError as exc:
            print("参数不对: %s" % exc)
        except Exception as exc:  # noqa: BLE001
            print("出错: %s" % exc)

    try:
        api.unfreeze()
    except Exception:  # noqa: BLE001
        pass
    session.detach()


if __name__ == "__main__":
    main()
