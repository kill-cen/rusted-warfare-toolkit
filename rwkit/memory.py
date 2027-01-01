#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows 进程内存读写 (纯 ctypes)。

对外接口:
    enum_processes() -> [(pid, name), ...]
    Memory(pid)  打开进程, 提供 scan / refine / write / 冻结
    memory_selftest()  在本进程里扫哨兵值并回写验证

CLI 包装在 scripts/rw_cheat_cli.py, 图形版在 scripts/rw_cheat_gui.py。
"""
from __future__ import annotations

import ctypes
import struct
import sys
import threading
import time
from ctypes import wintypes as wt

if sys.platform != "win32":
    raise ImportError("rwkit.memory 只能在 Windows 上使用")

k32 = ctypes.WinDLL("kernel32", use_last_error=True)

PROCESS_ALL_ACCESS = 0x1F0FFF
TH32CS_SNAPPROCESS = 0x00000002
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010

MEM_COMMIT = 0x00001000
MEM_PRIVATE = 0x00020000
PAGE_GUARD = 0x00000100
WRITABLE = {0x04, 0x08, 0x40, 0x80}  # RW, WRITECOPY, EXEC_RW, EXEC_WRITECOPY

k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
k32.OpenProcess.restype = wt.HANDLE
k32.CloseHandle.argtypes = [wt.HANDLE]
k32.CloseHandle.restype = wt.BOOL
k32.GetCurrentProcessId.argtypes = []
k32.GetCurrentProcessId.restype = wt.DWORD
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
k32.VirtualQueryEx.restype = ctypes.c_size_t
k32.ReadProcessMemory.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_size_t),
]
k32.ReadProcessMemory.restype = wt.BOOL
k32.WriteProcessMemory.argtypes = [
    wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
    ctypes.POINTER(ctypes.c_size_t),
]
k32.WriteProcessMemory.restype = wt.BOOL
k32.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
k32.Process32FirstW.argtypes = [wt.HANDLE, ctypes.c_void_p]
k32.Process32FirstW.restype = wt.BOOL
k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.c_void_p]
k32.Process32NextW.restype = wt.BOOL
k32.Module32FirstW.argtypes = [wt.HANDLE, ctypes.c_void_p]
k32.Module32FirstW.restype = wt.BOOL
k32.Module32NextW.argtypes = [wt.HANDLE, ctypes.c_void_p]
k32.Module32NextW.restype = wt.BOOL
k32.IsWow64Process.argtypes = [wt.HANDLE, ctypes.POINTER(wt.BOOL)]
k32.IsWow64Process.restype = wt.BOOL


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("BaseAddress", ctypes.c_void_p),
        ("AllocationBase", ctypes.c_void_p),
        ("AllocationProtect", wt.DWORD),
        ("PartitionId", wt.WORD),
        ("RegionSize", ctypes.c_size_t),
        ("State", wt.DWORD),
        ("Protect", wt.DWORD),
        ("Type", wt.DWORD),
    ]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("cntUsage", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", wt.DWORD),
        ("cntThreads", wt.DWORD),
        ("th32ParentProcessID", wt.DWORD),
        ("pcPriClassBase", wt.LONG),
        ("dwFlags", wt.DWORD),
        ("szExeFile", wt.WCHAR * 260),
    ]


class MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wt.DWORD),
        ("th32ModuleID", wt.DWORD),
        ("th32ProcessID", wt.DWORD),
        ("GlblcntUsage", wt.DWORD),
        ("ProccntUsage", wt.DWORD),
        ("modBaseAddr", ctypes.c_void_p),
        ("modBaseSize", wt.DWORD),
        ("hModule", wt.HANDLE),
        ("szModule", wt.WCHAR * 256),
        ("szExePath", wt.WCHAR * 260),
    ]


# ---------------------------------------------------------------- 进程枚举
def enum_processes():
    out = []
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        return out
    try:
        pe = PROCESSENTRY32W()
        pe.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = k32.Process32FirstW(snap, ctypes.byref(pe))
        while ok:
            out.append((int(pe.th32ProcessID), pe.szExeFile))
            ok = k32.Process32NextW(snap, ctypes.byref(pe))
    finally:
        k32.CloseHandle(snap)
    return out


def enum_modules(pid):
    """列出进程加载的模块: [{"name","path","base","size"}, ...]"""
    out = []
    snap = k32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, int(pid))
    if not snap or snap == ctypes.c_void_p(-1).value:
        return out
    try:
        me = MODULEENTRY32W()
        me.dwSize = ctypes.sizeof(MODULEENTRY32W)
        ok = k32.Module32FirstW(snap, ctypes.byref(me))
        while ok:
            out.append(
                {
                    "name": me.szModule,
                    "path": me.szExePath,
                    "base": int(me.modBaseAddr or 0),
                    "size": int(me.modBaseSize),
                }
            )
            ok = k32.Module32NextW(snap, ctypes.byref(me))
    finally:
        k32.CloseHandle(snap)
    return out


# ---------------------------------------------------------------- 内存读写
class Memory:
    def __init__(self, pid, self_handle=False):
        self.pid = int(pid)
        self.name = ""
        self._pseudo = bool(self_handle)
        if self._pseudo:
            k32.GetCurrentProcess.argtypes = []
            k32.GetCurrentProcess.restype = wt.HANDLE
            self.h = k32.GetCurrentProcess()
            self.name = "self"
        else:
            for p, n in enum_processes():
                if p == self.pid:
                    self.name = n
                    break
            self.h = k32.OpenProcess(PROCESS_ALL_ACCESS, False, self.pid)
            if not self.h:
                raise OSError(
                    "OpenProcess 失败, 错误码 %d (权限不足或进程已退出)" % ctypes.get_last_error()
                )
        self.wow64 = self._detect_wow64()
        self.kind = "int"
        self.candidates = []
        self._freeze_addr = []
        self._freeze_value = None
        self._stop = threading.Event()
        self._thread = None

    def _detect_wow64(self):
        flag = wt.BOOL(0)
        try:
            if k32.IsWow64Process(self.h, ctypes.byref(flag)):
                return bool(flag.value)
        except OSError:
            pass
        return False

    def _limit(self):
        return 0x1_0000_0000 if self.wow64 else 0x7FFF_FFFF_0000

    def writable_regions(self):
        mbi = MEMORY_BASIC_INFORMATION()
        size_mbi = ctypes.sizeof(mbi)
        addr = 0x10000
        limit = self._limit()
        while addr < limit:
            got = k32.VirtualQueryEx(self.h, ctypes.c_void_p(addr), ctypes.byref(mbi), size_mbi)
            if not got:
                break
            base = mbi.BaseAddress or 0
            size = int(mbi.RegionSize)
            if size <= 0:
                break
            if (
                mbi.State == MEM_COMMIT
                and mbi.Type == MEM_PRIVATE
                and (mbi.Protect & 0xFF) in WRITABLE
                and not (mbi.Protect & PAGE_GUARD)
            ):
                yield base, size
            nxt = base + size
            if nxt <= addr:
                break
            addr = nxt

    def read(self, addr, size):
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t(0)
        ok = k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got))
        if not ok or got.value == 0:
            return None
        return buf.raw[: got.value]

    def write_bytes(self, addr, data):
        buf = ctypes.create_string_buffer(data, len(data))
        got = ctypes.c_size_t(0)
        return bool(
            k32.WriteProcessMemory(self.h, ctypes.c_void_p(addr), buf, len(data), ctypes.byref(got))
        )

    def iter_blocks(self, chunk=4 * 1024 * 1024):
        for base, size in self.writable_regions():
            off = 0
            while off < size:
                n = min(chunk, size - off)
                data = self.read(base + off, n)
                if data is not None:
                    yield base + off, data
                else:
                    small = 0
                    while small < n:
                        m = min(0x10000, n - small)
                        d = self.read(base + off + small, m)
                        if d:
                            yield base + off + small, d
                        small += m
                off += n

    # -- 模块与特征码 -----------------------------------------------------
    def module(self, name):
        for m in enum_modules(self.pid):
            if m["name"].lower() == str(name).lower():
                return m
        raise KeyError("找不到模块: %s" % name)

    def readable_regions(self):
        mbi = MEMORY_BASIC_INFORMATION()
        size_mbi = ctypes.sizeof(mbi)
        addr = 0x10000
        limit = self._limit()
        while addr < limit:
            got = k32.VirtualQueryEx(self.h, ctypes.c_void_p(addr), ctypes.byref(mbi), size_mbi)
            if not got:
                break
            base = mbi.BaseAddress or 0
            size = int(mbi.RegionSize)
            if size <= 0:
                break
            protect = mbi.Protect & 0xFF
            if mbi.State == MEM_COMMIT and not (mbi.Protect & PAGE_GUARD) and protect != 0x01:
                yield base, size
            nxt = base + size
            if nxt <= addr:
                break
            addr = nxt

    def find_pattern(self, pattern_text, start=None, size=None, max_results=2000):
        """特征码扫描; start/size 为空时扫全部可读区域。"""
        from .signature import parse_pattern, scan_bytes

        data_pat, mask = parse_pattern(pattern_text)
        n = len(data_pat)
        results = []
        if start is not None and size is not None:
            ranges = [(int(start), int(size))]
        else:
            ranges = list(self.readable_regions())
        chunk = 4 * 1024 * 1024
        for base, length in ranges:
            off = 0
            while off < length and len(results) < max_results:
                n_read = min(chunk, length - off)
                data = self.read(base + off, n_read)
                if data:
                    for rel in scan_bytes(data, data_pat, mask):
                        results.append(base + off + rel)
                        if len(results) >= max_results:
                            break
                step = n_read - n + 1
                off += step if step > 0 else n_read
        return results

    def pack(self, value):
        if self.kind == "float":
            return struct.pack("<f", float(value))
        return struct.pack("<I", int(value) & 0xFFFFFFFF)

    def scan(self, value):
        pat = self.pack(value)
        found = []
        scanned = 0
        for base, data in self.iter_blocks():
            scanned += len(data)
            i = data.find(pat)
            while i != -1:
                if i + 4 <= len(data):
                    found.append(base + i)
                i = data.find(pat, i + 1)
        self.candidates = found
        return len(found), scanned

    def refine(self, value):
        keep = []
        for addr in self.candidates:
            data = self.read(addr, 4)
            if not data or len(data) < 4:
                continue
            if self.kind == "float":
                v = struct.unpack("<f", data[:4])[0]
                tgt = float(value)
                if abs(v - tgt) <= max(0.001, abs(tgt) * 1e-4):
                    keep.append(addr)
            else:
                if struct.unpack("<I", data[:4])[0] == (int(value) & 0xFFFFFFFF):
                    keep.append(addr)
        self.candidates = keep
        return len(keep)

    def write(self, value):
        pat = self.pack(value)
        ok = 0
        for addr in self.candidates:
            if self.write_bytes(addr, pat):
                ok += 1
        return ok

    def start_freeze(self, value):
        self.stop_freeze()
        self._freeze_value = value
        self._freeze_addr = list(self.candidates)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._freeze_loop, daemon=True)
        self._thread.start()
        return len(self._freeze_addr)

    def _freeze_loop(self):
        while not self._stop.is_set():
            pat = self.pack(self._freeze_value)
            for addr in self._freeze_addr:
                self.write_bytes(addr, pat)
            time.sleep(0.1)

    def stop_freeze(self):
        if self._thread is not None:
            self._stop.set()
            self._thread.join(timeout=1.0)
            self._thread = None
        self._freeze_addr = []

    def close(self):
        self.stop_freeze()
        if self.h and not self._pseudo:
            k32.CloseHandle(self.h)
        self.h = None


# ---------------------------------------------------------------- 自检
def memory_selftest(verbose=True):
    """在本进程里放一个哨兵值, 验证扫描和回写都正常。"""
    buf = (ctypes.c_uint32 * 16)()
    for i in range(16):
        buf[i] = 0x11111111 + i
    buf[7] = 0x13371337

    def say(text):
        if verbose:
            print(text)

    pid = int(k32.GetCurrentProcessId())
    try:
        mem = Memory(pid, self_handle=True)
    except OSError as exc:
        say("自检失败, 无法打开自身进程: %s" % exc)
        return False

    mem.kind = "int"
    n, scanned = mem.scan(0x13371337)
    base = ctypes.addressof(buf)
    sentinel_addr = base + 7 * 4
    hit = sentinel_addr in mem.candidates
    say("候选 %d 个, 已扫描 %.1f MB, 哨兵地址 0x%X, 命中: %s" % (n, scanned / 1048576.0, sentinel_addr, hit))
    if not hit:
        say("自检失败: 扫描没命中哨兵值")
        mem.close()
        return False

    mem.candidates = [sentinel_addr]
    ok_write = mem.write(0x2468ACE0) == 1 and buf[7] == 0x2468ACE0
    say("写入测试: %s" % ("通过" if ok_write else "失败"))
    mem.close()
    return ok_write
