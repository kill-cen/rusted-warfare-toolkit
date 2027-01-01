#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""铁锈战争 防护应用 (图形界面)

四个标签页:
  经济校验 — 地图账本 + 每 0.5/1 秒核对 + 拒绝回写 + 审计日志
  签名寻址 — 进程模块 + 特征码扫描, 命中地址可直接填入经济校验
  完整性   — 模块代码段 SHA256 基线 / 校验
  快照     — 指定地址数值快照, 保存与对比

运行: python scripts/rw_app.py  或双击 run_app.bat
"""
from __future__ import annotations

import os
import queue
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.adapters import FileSource, MemorySource  # noqa: E402
from rwkit.assistant import LocalModel, explain  # noqa: E402
from rwkit.demo import run_demo  # noqa: E402
from rwkit.economy import load_profile  # noqa: E402
from rwkit.events import EventFeed  # noqa: E402
from rwkit.guard import run_guard  # noqa: E402
from rwkit.integrity import (  # noqa: E402
    build_baseline,
    load_baseline,
    save_baseline,
    verify_baseline,
)
from rwkit.memory import Memory, enum_modules  # noqa: E402
from rwkit.report import ReportWriter  # noqa: E402
from rwkit.signature import parse_pattern  # noqa: E402
from rwkit.snapshot import (  # noqa: E402
    capture,
    diff,
    digest,
    load_snapshot,
    parse_field,
    save_snapshot,
)
from rwkit.summary import load_records, render_stats  # noqa: E402


# ============================================================ 经济校验
class GuardTab(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self.queue = queue.Queue()
        self.stop_event = None
        self.worker = None
        self.counts = {"rounds": 0, "ok": 0, "bad": 0, "fixed": 0}
        self._build()
        self.after(120, self._drain)

    def _build(self):
        self.columnconfigure(1, weight=1)
        row = 0

        ttk.Label(self, text="地图档案:").grid(row=row, column=0, sticky="w", pady=3)
        f1 = ttk.Frame(self)
        f1.grid(row=row, column=1, sticky="we", pady=3)
        f1.columnconfigure(0, weight=1)
        self.map_var = tk.StringVar(value=os.path.join(ROOT, "examples", "map_example.json"))
        ttk.Entry(f1, textvariable=self.map_var).grid(row=0, column=0, sticky="we")
        ttk.Button(f1, text="浏览", width=6, command=self._pick_map).grid(row=0, column=1, padx=4)
        row += 1

        ttk.Label(self, text="数据源:").grid(row=row, column=0, sticky="w", pady=3)
        f2 = ttk.Frame(self)
        f2.grid(row=row, column=1, sticky="we", pady=3)
        self.source_var = tk.StringVar(value="演示")
        for text in ("演示", "文件", "内存"):
            ttk.Radiobutton(f2, text=text, variable=self.source_var, value=text).pack(
                side="left", padx=(0, 12)
            )
        row += 1

        ttk.Label(self, text="文件路径:").grid(row=row, column=0, sticky="w", pady=3)
        f3 = ttk.Frame(self)
        f3.grid(row=row, column=1, sticky="we", pady=3)
        f3.columnconfigure(0, weight=1)
        self.feed_var = tk.StringVar()
        ttk.Entry(f3, textvariable=self.feed_var).grid(row=0, column=0, sticky="we")
        ttk.Button(f3, text="浏览", width=6, command=self._pick_feed).grid(row=0, column=1, padx=4)
        row += 1

        ttk.Label(self, text="进程与地址:").grid(row=row, column=0, sticky="w", pady=3)
        f4 = ttk.Frame(self)
        f4.grid(row=row, column=1, sticky="we", pady=3)
        ttk.Label(f4, text="PID").pack(side="left")
        self.pid_var = tk.StringVar()
        ttk.Entry(f4, textvariable=self.pid_var, width=10).pack(side="left", padx=4)
        ttk.Label(f4, text="地址").pack(side="left", padx=(10, 0))
        self.addr_var = tk.StringVar()
        ttk.Entry(f4, textvariable=self.addr_var, width=18).pack(side="left", padx=4)
        row += 1

        ttk.Label(self, text="间隔 / 容差:").grid(row=row, column=0, sticky="w", pady=3)
        f5 = ttk.Frame(self)
        f5.grid(row=row, column=1, sticky="we", pady=3)
        ttk.Label(f5, text="间隔秒").pack(side="left")
        self.interval_var = tk.StringVar(value="0.5")
        ttk.Combobox(
            f5, textvariable=self.interval_var, values=("0.25", "0.5", "1.0"), width=6
        ).pack(side="left", padx=4)
        ttk.Label(f5, text="容差").pack(side="left", padx=(10, 0))
        self.tolerance_var = tk.StringVar(value="5")
        ttk.Entry(f5, textvariable=self.tolerance_var, width=8).pack(side="left", padx=4)
        row += 1

        ttk.Label(self, text="拒绝处置:").grid(row=row, column=0, sticky="w", pady=3)
        f6 = ttk.Frame(self)
        f6.grid(row=row, column=1, sticky="we", pady=3)
        self.fix_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(f6, text="拒绝时回写期望值", variable=self.fix_var).pack(side="left")
        ttk.Label(f6, text="连拒轮数").pack(side="left", padx=(12, 0))
        self.fix_after_var = tk.StringVar(value="1")
        ttk.Entry(f6, textvariable=self.fix_after_var, width=5).pack(side="left", padx=4)
        row += 1

        ttk.Label(self, text="事件流:").grid(row=row, column=0, sticky="w", pady=3)
        f7 = ttk.Frame(self)
        f7.grid(row=row, column=1, sticky="we", pady=3)
        f7.columnconfigure(0, weight=1)
        self.events_var = tk.StringVar()
        ttk.Entry(f7, textvariable=self.events_var).grid(row=0, column=0, sticky="we")
        ttk.Button(f7, text="浏览", width=6, command=self._pick_events).grid(row=0, column=1, padx=4)
        row += 1

        ttk.Label(self, text="审计日志:").grid(row=row, column=0, sticky="w", pady=3)
        f8 = ttk.Frame(self)
        f8.grid(row=row, column=1, sticky="we", pady=3)
        f8.columnconfigure(0, weight=1)
        self.log_var = tk.StringVar()
        ttk.Entry(f8, textvariable=self.log_var).grid(row=0, column=0, sticky="we")
        ttk.Button(f8, text="浏览", width=6, command=self._pick_log).grid(row=0, column=1, padx=4)
        row += 1

        f9 = ttk.Frame(self)
        f9.grid(row=row, column=0, columnspan=2, sticky="w", pady=6)
        self.start_btn = ttk.Button(f9, text="开始", command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(f9, text="停止", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=6)
        ttk.Button(f9, text="清空表格", command=self._clear).pack(side="left", padx=6)
        self.count_var = tk.StringVar(value="轮次 0 | 通过 0 | 拒绝 0 | 回写 0")
        ttk.Label(f9, textvariable=self.count_var).pack(side="left", padx=12)
        row += 1

        cols = ("index", "expected", "actual", "drift", "verdict", "reason")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=10)
        for col, text, width in (
            ("index", "轮次", 50),
            ("expected", "期望", 90),
            ("actual", "实际", 90),
            ("drift", "偏差", 80),
            ("verdict", "结果", 50),
            ("reason", "原因", 280),
        ):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="w")
        self.tree.grid(row=row, column=0, columnspan=2, sticky="nsew", pady=4)
        self.rowconfigure(row, weight=1)
        row += 1

        self.message = tk.Text(self, height=4)
        self.message.grid(row=row, column=0, columnspan=2, sticky="we")

    # -- 文件选择 --------------------------------------------------------
    def _pick(self, var):
        path = filedialog.askopenfilename()
        if path:
            var.set(path)

    def _pick_map(self):
        self._pick(self.map_var)

    def _pick_feed(self):
        self._pick(self.feed_var)

    def _pick_events(self):
        self._pick(self.events_var)

    def _pick_log(self):
        path = filedialog.asksaveasfilename(defaultextension=".jsonl")
        if path:
            self.log_var.set(path)

    def set_address(self, addr_text):
        self.addr_var.set(addr_text)
        self.source_var.set("内存")

    # -- 运行控制 --------------------------------------------------------
    def start(self):
        if self.worker is not None and self.worker.is_alive():
            messagebox.showinfo("提示", "已经在跑了")
            return
        try:
            profile = load_profile(self.map_var.get().strip())
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("地图档案错误", str(exc))
            return
        try:
            interval = float(self.interval_var.get())
            tolerance = float(self.tolerance_var.get())
            fix_after = max(1, int(self.fix_after_var.get()))
        except ValueError:
            messagebox.showerror("参数错误", "间隔、容差、连拒轮数必须是数字")
            return

        mode = self.source_var.get()
        source = None
        if mode == "文件":
            path = self.feed_var.get().strip()
            if not path:
                messagebox.showerror("数据源错误", "先选 credits JSON 文件")
                return
            source = FileSource(path)
        elif mode == "内存":
            try:
                pid = int(self.pid_var.get().strip())
                addr = int(self.addr_var.get().strip(), 0)
                source = MemorySource(pid, addr, kind=profile.credit_type)
            except Exception as exc:  # noqa: BLE001
                messagebox.showerror("数据源错误", str(exc))
                return

        events = EventFeed(self.events_var.get().strip()) if self.events_var.get().strip() else None
        log_path = self.log_var.get().strip() or None
        writer = ReportWriter(log_path) if log_path else None
        fix = bool(self.fix_var.get())

        self.stop_event = threading.Event()
        self.counts = {"rounds": 0, "ok": 0, "bad": 0, "fixed": 0}
        self._refresh_counts()
        self.tree.delete(*self.tree.get_children())
        self._set_running(True)

        def echo(text):
            self.queue.put(("text", str(text)))

        def report(rec):
            if writer is not None:
                try:
                    writer.write(rec)
                except Exception as exc:  # noqa: BLE001
                    echo("写日志失败: %s" % exc)
            self.queue.put(("round", rec))

        def work():
            try:
                if mode == "演示":
                    run_demo(
                        profile,
                        interval=interval,
                        rounds=8,
                        tolerance=tolerance,
                        echo=echo,
                        report=report,
                        sleep=lambda dt: self.stop_event.wait(dt),
                    )
                else:
                    run_guard(
                        profile,
                        source,
                        interval=interval,
                        tolerance=tolerance,
                        fix=fix,
                        fix_after=fix_after,
                        events=events,
                        echo=echo,
                        report=report,
                        stop_event=self.stop_event,
                    )
            except Exception as exc:  # noqa: BLE001
                echo("出错: %s" % exc)
            finally:
                self.queue.put(("done", None))

        self.message.delete("1.0", "end")
        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    def stop(self):
        if self.stop_event is not None:
            self.stop_event.set()

    def _set_running(self, running):
        self.start_btn.config(state="disabled" if running else "normal")
        self.stop_btn.config(state="normal" if running else "disabled")

    def _clear(self):
        self.tree.delete(*self.tree.get_children())

    def _refresh_counts(self):
        c = self.counts
        self.count_var.set(
            "轮次 %d | 通过 %d | 拒绝 %d | 回写 %d"
            % (c["rounds"], c["ok"], c["bad"], c["fixed"])
        )

    def _add_round(self, rec):
        self.counts["rounds"] += 1
        if rec.get("ok"):
            self.counts["ok"] += 1
        else:
            self.counts["bad"] += 1
        if rec.get("corrected"):
            self.counts["fixed"] += 1
        self.tree.insert(
            "",
            "end",
            values=(
                rec.get("index", ""),
                "%.2f" % rec.get("expected", 0),
                "%.2f" % rec.get("actual", 0),
                "%+.2f" % rec.get("drift", 0),
                "通过" if rec.get("ok") else "拒绝",
                rec.get("reason", ""),
            ),
        )
        rows = self.tree.get_children()
        if len(rows) > 300:
            self.tree.delete(rows[0])
        self.tree.yview_moveto(1.0)
        self._refresh_counts()

    def _append_message(self, text):
        self.message.insert("end", text + "\n")
        self.message.see("end")

    def _drain(self):
        try:
            while True:
                kind, payload = self.queue.get_nowait()
                if kind == "round":
                    self._add_round(payload)
                elif kind == "text":
                    self._append_message(payload)
                elif kind == "done":
                    self._set_running(False)
                    self._refresh_counts()
        except queue.Empty:
            pass
        self.after(120, self._drain)


# ============================================================ 签名寻址
class SignatureTab(ttk.Frame):
    def __init__(self, master, on_pick=None):
        super().__init__(master, padding=10)
        self.on_pick = on_pick
        self.mods = []
        self._build()

    def _build(self):
        self.columnconfigure(1, weight=1)

        ttk.Label(self, text="PID:").grid(row=0, column=0, sticky="w", pady=3)
        self.pid_var = tk.StringVar()
        ttk.Entry(self, textvariable=self.pid_var, width=12).grid(row=0, column=1, sticky="w", pady=3)

        top = ttk.Frame(self)
        top.grid(row=1, column=0, columnspan=2, sticky="we", pady=3)
        ttk.Label(top, text="模块:").pack(side="left")
        self.mod_var = tk.StringVar()
        self.mod_box = ttk.Combobox(top, textvariable=self.mod_var, state="readonly", width=40)
        self.mod_box.pack(side="left", padx=4)
        ttk.Button(top, text="刷新模块", command=self.refresh_modules).pack(side="left", padx=2)

        ttk.Label(self, text="特征码:").grid(row=2, column=0, sticky="w", pady=3)
        self.pat_var = tk.StringVar(value="48 8B 05 ?? ?? ?? ??")
        ttk.Entry(self, textvariable=self.pat_var).grid(row=2, column=1, sticky="we", pady=3)

        btns = ttk.Frame(self)
        btns.grid(row=3, column=0, columnspan=2, sticky="w", pady=3)
        ttk.Button(btns, text="扫描", command=self.scan).pack(side="left")
        ttk.Button(btns, text="填入经济校验地址", command=self.pick).pack(side="left", padx=6)
        self.count_var = tk.StringVar(value="未扫描")
        ttk.Label(btns, textvariable=self.count_var).pack(side="left", padx=10)

        self.listbox = tk.Listbox(self, height=14)
        self.listbox.grid(row=4, column=0, columnspan=2, sticky="nsew", pady=4)
        self.rowconfigure(4, weight=1)

    def refresh_modules(self):
        try:
            pid = int(self.pid_var.get().strip())
        except ValueError:
            messagebox.showerror("PID 错误", "先填 PID")
            return
        try:
            self.mods = enum_modules(pid)
        except OSError as exc:
            messagebox.showerror("枚举模块失败", str(exc))
            return
        values = ["(全部可读区域)"] + [
            "%s  0x%X  %d KB" % (m["name"], m["base"], m["size"] // 1024) for m in self.mods
        ]
        self.mod_box["values"] = values
        self.mod_box.current(0)

    def scan(self):
        try:
            parse_pattern(self.pat_var.get())
        except ValueError as exc:
            messagebox.showerror("特征码错误", str(exc))
            return
        try:
            pid = int(self.pid_var.get().strip())
        except ValueError:
            messagebox.showerror("PID 错误", "先填 PID")
            return
        start = size = None
        idx = self.mod_box.current()
        if idx > 0 and idx - 1 < len(self.mods):
            m = self.mods[idx - 1]
            start, size = m["base"], m["size"]
        try:
            mem = Memory(pid)
        except OSError as exc:
            messagebox.showerror("挂接失败", str(exc))
            return
        try:
            hits = mem.find_pattern(self.pat_var.get(), start, size)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("扫描失败", str(exc))
            hits = []
        finally:
            mem.close()
        self.listbox.delete(0, "end")
        for addr in hits[:500]:
            self.listbox.insert("end", "0x%X" % addr)
        self.count_var.set("命中 %d 个%s" % (len(hits), " (只显示前 500)" if len(hits) > 500 else ""))

    def pick(self):
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showinfo("提示", "先在结果里选一个地址")
            return
        addr_text = self.listbox.get(sel[0])
        if self.on_pick is not None:
            self.on_pick(addr_text)


# ============================================================ 完整性
class IntegrityTab(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self.mods = []
        self._build()

    def _build(self):
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="PID:").pack(side="left")
        self.pid_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.pid_var, width=10).pack(side="left", padx=4)
        ttk.Label(top, text="模块:").pack(side="left", padx=(10, 0))
        self.mod_var = tk.StringVar()
        self.mod_box = ttk.Combobox(top, textvariable=self.mod_var, state="readonly", width=30)
        self.mod_box.pack(side="left", padx=4)
        ttk.Button(top, text="刷新模块", command=self.refresh_modules).pack(side="left", padx=2)

        btns = ttk.Frame(self)
        btns.pack(fill="x", pady=6)
        ttk.Button(btns, text="生成基线并保存", command=self.make_baseline).pack(side="left")
        ttk.Button(btns, text="载入基线并校验", command=self.verify).pack(side="left", padx=8)

        self.text = tk.Text(self, height=16)
        self.text.pack(fill="both", expand=True)

    def refresh_modules(self):
        try:
            pid = int(self.pid_var.get().strip())
        except ValueError:
            messagebox.showerror("PID 错误", "先填 PID")
            return
        try:
            self.mods = enum_modules(pid)
        except OSError as exc:
            messagebox.showerror("枚举模块失败", str(exc))
            return
        self.mod_box["values"] = ["(全部模块)"] + [m["name"] for m in self.mods]
        self.mod_box.current(0)

    def _chosen_names(self):
        idx = self.mod_box.current()
        if idx <= 0 or idx - 1 >= len(self.mods):
            return None
        return [self.mods[idx - 1]["name"]]

    def make_baseline(self):
        try:
            pid = int(self.pid_var.get().strip())
        except ValueError:
            messagebox.showerror("PID 错误", "先填 PID")
            return
        try:
            mem = Memory(pid)
        except OSError as exc:
            messagebox.showerror("挂接失败", str(exc))
            return
        try:
            baseline = build_baseline(mem, self._chosen_names())
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("生成基线失败", str(exc))
            return
        finally:
            mem.close()
        path = filedialog.asksaveasfilename(defaultextension=".json")
        if not path:
            return
        save_baseline(path, baseline)
        self.text.delete("1.0", "end")
        self.text.insert("end", "基线已保存: %s\n" % path)
        for name, rec in baseline.get("modules", {}).items():
            self.text.insert("end", "  %-30s %s\n" % (name, rec["hash"][:16]))

    def verify(self):
        try:
            pid = int(self.pid_var.get().strip())
        except ValueError:
            messagebox.showerror("PID 错误", "先填 PID")
            return
        path = filedialog.askopenfilename()
        if not path:
            return
        try:
            baseline = load_baseline(path)
            mem = Memory(pid)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("载入失败", str(exc))
            return
        try:
            results = verify_baseline(mem, baseline)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("校验失败", str(exc))
            return
        finally:
            mem.close()
        self.text.delete("1.0", "end")
        for item in results:
            mark = "通过" if item["ok"] else "不通过 (%s)" % item["reason"]
            self.text.insert("end", "%-30s %s\n" % (item["name"], mark))


# ============================================================ 快照
class SnapshotTab(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=10)
        self._build()

    def _build(self):
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="PID:").pack(side="left")
        self.pid_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.pid_var, width=10).pack(side="left", padx=4)

        ttk.Label(self, text="监视字段 (每行: 名称=地址:类型, 类型为 int 或 float):").pack(
            anchor="w", pady=(8, 2)
        )
        self.fields_text = tk.Text(self, height=6)
        self.fields_text.pack(fill="x")
        self.fields_text.insert("end", "金钱=0x00000000:int\n")

        btns = ttk.Frame(self)
        btns.pack(fill="x", pady=6)
        ttk.Button(btns, text="采集并保存快照", command=self.take).pack(side="left")
        ttk.Button(btns, text="选快照文件对比", command=self.compare).pack(side="left", padx=8)

        self.result = tk.Text(self, height=12)
        self.result.pack(fill="both", expand=True)

    def _fields(self):
        fields = []
        errors = []
        for line in self.fields_text.get("1.0", "end").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                fields.append(parse_field(line))
            except ValueError as exc:
                errors.append(str(exc))
        if errors:
            raise ValueError("; ".join(errors))
        if not fields:
            raise ValueError("至少填一个字段")
        return fields

    def _capture_now(self):
        pid = int(self.pid_var.get().strip())
        fields = self._fields()
        mem = Memory(pid)
        try:
            return capture(mem, fields)
        finally:
            mem.close()

    def take(self):
        try:
            values = self._capture_now()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("采集失败", str(exc))
            return
        path = filedialog.asksaveasfilename(defaultextension=".json")
        if not path:
            return
        save_snapshot(path, values)
        self.result.delete("1.0", "end")
        self.result.insert("end", "已保存 %s\n摘要 %s\n" % (path, digest(values)[:32]))
        for k, v in values.items():
            self.result.insert("end", "  %-20s %s\n" % (k, v))

    def compare(self):
        path = filedialog.askopenfilename()
        if not path:
            return
        try:
            record = load_snapshot(path)
            before = record.get("values", {})
            after = self._capture_now()
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("对比失败", str(exc))
            return
        changes = diff(before, after)
        self.result.delete("1.0", "end")
        if not changes:
            self.result.insert("end", "没有变化, 摘要一致: %s\n" % digest(after)[:32])
            return
        self.result.insert("end", "有 %d 个字段变化:\n" % len(changes))
        for name, (old, new) in changes.items():
            self.result.insert("end", "  %-20s %s -> %s\n" % (name, old, new))


# ============================================================ 主窗口
class AssistantTab(ttk.Frame):
    """解释汇总: 读审计日志, 本地统计 + 可选本地小模型写说明 (只解释, 不判定)。"""

    def __init__(self, master):
        super().__init__(master, padding=10)
        self.queue = queue.Queue()
        self._build()
        self.after(120, self._drain)

    def _build(self):
        top = ttk.Frame(self)
        top.pack(fill="x")
        ttk.Label(top, text="审计日志:").pack(side="left")
        self.log_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.log_var, width=60).pack(side="left", padx=4, fill="x", expand=True)
        ttk.Button(top, text="浏览", width=6, command=self._pick_log).pack(side="left")

        row2 = ttk.Frame(self)
        row2.pack(fill="x", pady=4)
        ttk.Label(row2, text="模型地址:").pack(side="left")
        self.endpoint_var = tk.StringVar(
            value="http://127.0.0.1:11434/v1/chat/completions"
        )
        ttk.Entry(row2, textvariable=self.endpoint_var, width=44).pack(side="left", padx=4)
        ttk.Label(row2, text="模型名:").pack(side="left", padx=(8, 0))
        self.model_var = tk.StringVar(value="qwen2.5:3b")
        ttk.Entry(row2, textvariable=self.model_var, width=16).pack(side="left", padx=4)

        btns = ttk.Frame(self)
        btns.pack(fill="x", pady=4)
        ttk.Button(btns, text="生成解释汇总", command=lambda: self.generate(True)).pack(side="left")
        ttk.Button(btns, text="只算统计", command=lambda: self.generate(False)).pack(side="left", padx=8)
        self.note_var = tk.StringVar(value="模型只做解释，不参与判定；连不上时自动用模板。")
        ttk.Label(btns, textvariable=self.note_var).pack(side="left", padx=8)

        self.text = tk.Text(self, height=20)
        self.text.pack(fill="both", expand=True, pady=4)

    def _pick_log(self):
        path = filedialog.askopenfilename()
        if path:
            self.log_var.set(path)

    def generate(self, use_model):
        path = self.log_var.get().strip()
        if not path:
            messagebox.showwarning("缺日志", "先选审计日志 JSONL 文件")
            return
        try:
            records = load_records(path)
        except OSError as exc:
            messagebox.showerror("读取日志失败", str(exc))
            return
        self.text.delete("1.0", "end")
        self.text.insert("end", "正在汇总...\n")
        endpoint = self.endpoint_var.get().strip()
        model_name = self.model_var.get().strip()

        def work():
            model = LocalModel(endpoint=endpoint, model=model_name) if use_model else None
            result = explain(records, model)
            self.queue.put(result)

        threading.Thread(target=work, daemon=True).start()

    def _drain(self):
        try:
            while True:
                self._show(self.queue.get_nowait())
        except queue.Empty:
            pass
        self.after(120, self._drain)

    def _show(self, result):
        summary = result["summary"]
        self.text.delete("1.0", "end")
        self.text.insert("end", render_stats(summary) + "\n\n")
        self.text.insert(
            "end", "解释来源: %s\n" % ("本地模型" if result.get("source") == "model" else "模板")
        )
        if result.get("error"):
            self.text.insert("end", "模型不可用, 已用模板替代: %s\n" % result["error"])
        self.text.insert("end", "\n" + result["explanation"] + "\n")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("铁锈战争 防护应用")
        self.geometry("920x700")
        self.minsize(820, 620)
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        self.guard_tab = GuardTab(self.nb)
        self.sig_tab = SignatureTab(self.nb, on_pick=self.guard_tab.set_address)
        self.integrity_tab = IntegrityTab(self.nb)
        self.snapshot_tab = SnapshotTab(self.nb)
        self.assistant_tab = AssistantTab(self.nb)
        self.nb.add(self.guard_tab, text="经济校验")
        self.nb.add(self.sig_tab, text="签名寻址")
        self.nb.add(self.integrity_tab, text="完整性")
        self.nb.add(self.snapshot_tab, text="快照")
        self.nb.add(self.assistant_tab, text="解释汇总")
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def on_close(self):
        try:
            self.guard_tab.stop()
        except Exception:  # noqa: BLE001
            pass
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
