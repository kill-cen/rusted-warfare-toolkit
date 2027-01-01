#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""铁锈战争 (Rusted Warfare) 内存修改器 —— Windows 图形版。

依赖 Python 3 自带的 tkinter。
运行: python scripts/rw_cheat_gui.py, 或双击仓库根目录的 run_gui.bat
"""
from __future__ import annotations

import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.memory import Memory, enum_processes  # noqa: E402


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("铁锈战争 内存修改器")
        self.geometry("700x580")
        self.minsize(620, 480)
        self.mem = None
        self.proc_map = {}
        self.busy = False
        self.buttons = []
        self._build()
        self.refresh_procs()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    # ------------------------------------------------------------ 界面
    def _build(self):
        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")
        ttk.Label(top, text="进程:").pack(side="left")
        self.proc_box = ttk.Combobox(top, width=40, state="readonly")
        self.proc_box.pack(side="left", padx=4)
        for text, cmd in (("刷新", self.refresh_procs), ("挂接", self.attach)):
            b = ttk.Button(top, text=text, width=6, command=cmd)
            b.pack(side="left", padx=2)
            self.buttons.append(b)
        self.attach_label = ttk.Label(top, text="未挂接")
        self.attach_label.pack(side="left", padx=6)

        mid = ttk.Frame(self, padding=(8, 0, 8, 2))
        mid.pack(fill="x")
        ttk.Label(mid, text="数值:").pack(side="left")
        self.value_var = tk.StringVar()
        ttk.Entry(mid, textvariable=self.value_var, width=16).pack(side="left", padx=4)
        self.kind_var = tk.StringVar(value="int")
        ttk.Radiobutton(mid, text="整数 (4 字节)", variable=self.kind_var, value="int").pack(
            side="left", padx=(6, 0)
        )
        ttk.Radiobutton(mid, text="浮点 (4 字节)", variable=self.kind_var, value="float").pack(
            side="left", padx=(6, 0)
        )

        btns = ttk.Frame(self, padding=(8, 6, 8, 2))
        btns.pack(fill="x")
        for text, cmd in (
            ("首次扫描", self.first_scan),
            ("再次扫描", self.next_scan),
            ("写入", self.do_write),
            ("冻结", self.do_freeze),
            ("解除冻结", self.do_unfreeze),
        ):
            b = ttk.Button(btns, text=text, command=cmd)
            b.pack(side="left", padx=3)
            self.buttons.append(b)

        ttk.Label(
            self,
            padding=(8, 2, 8, 2),
            foreground="#555555",
            wraplength=660,
            justify="left",
            text="步骤: 挂接进程 → 输入游戏里显示的金钱数字点首次扫描 → 回游戏花点钱 → "
                 "输入新数字点再次扫描, 重复到候选只剩几个 → 填目标数值点冻结。",
        ).pack(fill="x")

        self.count_label = ttk.Label(self, text="候选 0 个", padding=(8, 4, 8, 2))
        self.count_label.pack(anchor="w")

        box = ttk.Frame(self, padding=(8, 0, 8, 4))
        box.pack(fill="both", expand=True)
        scroll = ttk.Scrollbar(box, orient="vertical")
        self.listbox = tk.Listbox(box, height=12, yscrollcommand=scroll.set)
        scroll.config(command=self.listbox.yview)
        scroll.pack(side="right", fill="y")
        self.listbox.pack(side="left", fill="both", expand=True)

        self.status_var = tk.StringVar(value="就绪")
        ttk.Label(
            self, textvariable=self.status_var, padding=(8, 4, 8, 8), relief="sunken", anchor="w"
        ).pack(fill="x")

    # ------------------------------------------------------------ 进程
    def refresh_procs(self):
        try:
            procs = enum_processes()
        except OSError:
            procs = []
        matches = []
        others = []
        for pid, name in sorted(procs, key=lambda p: p[1].lower()):
            low = name.lower()
            label = "%6d   %s" % (pid, name)
            if "rusted" in low or low in ("java.exe", "javaw.exe"):
                matches.append(label)
            else:
                others.append(label)
        items = matches or others
        self.proc_map = {label: int(label.split()[0]) for label in items}
        self.proc_box["values"] = items
        if items:
            self.proc_box.current(0)
        self.status_var.set("找到 %d 个候选进程, 已按 rusted / java 优先排序" % len(items))

    def attach(self):
        pid = self.proc_map.get(self.proc_box.get())
        if not pid:
            messagebox.showwarning("选进程", "先在列表里选一个进程")
            return
        try:
            if self.mem is not None:
                self.mem.stop_freeze()
                self.mem.close()
            self.mem = Memory(pid)
        except OSError as exc:
            messagebox.showerror("挂接失败", str(exc))
            return
        self.attach_label.config(text="已挂接: %s (PID %d)" % (self.mem.name, self.mem.pid))
        self.mem.kind = self.kind_var.get()
        self.refresh_list()
        self.status_var.set("已挂接 PID %d (%s), 可以开始扫描" % (self.mem.pid, self.mem.name))

    # ------------------------------------------------------------ 工具
    def set_busy(self, busy):
        self.busy = busy
        state = "disabled" if busy else "normal"
        for b in self.buttons:
            b.config(state=state)

    def check_attached(self):
        if self.mem is None:
            messagebox.showwarning("还没挂接", "先选进程并点挂接")
            return False
        return True

    def parse_value(self):
        text = self.value_var.get().strip()
        if not text:
            raise ValueError("先在上面输入数值")
        if self.kind_var.get() == "float":
            return float(text)
        return int(text, 10)

    def refresh_list(self):
        addrs = self.mem.candidates if self.mem is not None else []
        self.count_label.config(text="候选 %d 个" % len(addrs))
        self.listbox.delete(0, "end")
        for a in addrs[:200]:
            self.listbox.insert("end", "0x%X" % a)
        if len(addrs) > 200:
            self.listbox.insert("end", "... 还有 %d 个未显示" % (len(addrs) - 200))

    def fail(self, exc):
        self.set_busy(False)
        self.status("出错: %s" % exc)
        messagebox.showerror("出错", str(exc))

    # ------------------------------------------------------------ 操作
    def first_scan(self):
        if self.busy or not self.check_attached():
            return
        try:
            value = self.parse_value()
        except ValueError as exc:
            messagebox.showwarning("数值不对", str(exc))
            return
        self.mem.kind = self.kind_var.get()
        mem = self.mem
        self.set_busy(True)
        self.status("正在扫描, 大约几秒到十几秒...")

        def work():
            try:
                n, scanned = mem.scan(value)
                msg = "扫描 %.1f MB, 命中 %d 个地址" % (scanned / 1048576.0, n)
                self.after(0, lambda: self.after_scan(msg))
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda: self.fail(exc))

        threading.Thread(target=work, daemon=True).start()

    def next_scan(self):
        if self.busy or not self.check_attached():
            return
        if not self.mem.candidates:
            messagebox.showinfo("提示", "还没有候选地址, 先点首次扫描")
            return
        try:
            value = self.parse_value()
        except ValueError as exc:
            messagebox.showwarning("数值不对", str(exc))
            return
        self.mem.kind = self.kind_var.get()
        mem = self.mem
        self.set_busy(True)
        self.status("正在过滤候选...")

        def work():
            try:
                n = mem.refine(value)
                self.after(0, lambda: self.after_scan("剩余候选 %d 个" % n))
            except Exception as exc:  # noqa: BLE001
                self.after(0, lambda: self.fail(exc))

        threading.Thread(target=work, daemon=True).start()

    def after_scan(self, msg):
        self.set_busy(False)
        self.refresh_list()
        self.status(msg)

    def do_write(self):
        if self.busy or not self.check_attached():
            return
        if not self.mem.candidates:
            messagebox.showinfo("提示", "还没有候选地址, 先点首次扫描")
            return
        try:
            value = self.parse_value()
        except ValueError as exc:
            messagebox.showwarning("数值不对", str(exc))
            return
        self.mem.kind = self.kind_var.get()
        try:
            ok = self.mem.write(value)
        except Exception as exc:  # noqa: BLE001
            self.fail(exc)
            return
        self.status("已写入 %d / %d 个地址" % (ok, len(self.mem.candidates)))

    def do_freeze(self):
        if self.busy or not self.check_attached():
            return
        if not self.mem.candidates:
            messagebox.showinfo("提示", "还没有候选地址, 先点首次扫描")
            return
        try:
            value = self.parse_value()
        except ValueError as exc:
            messagebox.showwarning("数值不对", str(exc))
            return
        self.mem.kind = self.kind_var.get()
        try:
            n = self.mem.start_freeze(value)
        except Exception as exc:  # noqa: BLE001
            self.fail(exc)
            return
        self.status("已冻结 %d 个地址, 每 0.1 秒写入一次 %s" % (n, self.value_var.get().strip()))

    def do_unfreeze(self):
        if self.mem is None:
            return
        self.mem.stop_freeze()
        self.status("已解除冻结")

    def on_close(self):
        if self.mem is not None:
            self.mem.stop_freeze()
            self.mem.close()
        self.destroy()


def main():
    app = App()
    if "--smoke" in sys.argv:
        app.withdraw()
        app.update()
        app.destroy()
        print("GUI 自检通过")
        return
    app.mainloop()


if __name__ == "__main__":
    main()
