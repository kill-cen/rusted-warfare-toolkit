#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""审计日志: 把每一轮的校验记录写成 JSONL, 可选 POST 到远端。"""
from __future__ import annotations

import json
import time
import urllib.request


class ReportWriter:
    def __init__(self, path=None, url=None, timeout=2.0):
        self.path = path
        self.url = url
        self.timeout = float(timeout)
        self.count = 0

    def write(self, record):
        rec = dict(record)
        rec.setdefault("t", time.strftime("%Y-%m-%d %H:%M:%S"))
        rec["seq"] = self.count + 1
        self.count += 1
        line = json.dumps(rec, ensure_ascii=False)
        if self.path:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        else:
            print(line)
        if self.url:
            self._post(line)
        return rec

    def _post(self, line):
        try:
            req = urllib.request.Request(
                self.url,
                data=line.encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self.timeout):
                pass
        except Exception:  # noqa: BLE001
            # 上报失败不影响校验本身
            pass
