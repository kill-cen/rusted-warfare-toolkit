#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""审计日志统计: 把 JSONL 记录汇总成数字, 给解释助手当输入。

这里全是确定性计算 (计数 / 最大值 / 原因分布), 不依赖任何模型。
"""
from __future__ import annotations

import json
from collections import Counter


def load_records(path):
    records = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                records.append(obj)
    return records


def _num(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def summarize(records, max_samples=5):
    total = len(records)
    rejects = [r for r in records if not r.get("ok")]
    reasons = Counter(str(r.get("reason") or "未注明") for r in rejects)
    corrected = sum(1 for r in records if r.get("corrected"))
    drifts = [abs(_num(r.get("drift", 0))) for r in records]
    max_drift = max(drifts) if drifts else 0.0

    samples = []
    for r in rejects[:max_samples]:
        samples.append(
            {
                "index": r.get("index"),
                "expected": r.get("expected"),
                "actual": r.get("actual"),
                "drift": r.get("drift"),
                "reason": str(r.get("reason") or "")[:200],
            }
        )

    return {
        "total": total,
        "passed": total - len(rejects),
        "rejected": len(rejects),
        "corrected": corrected,
        "max_abs_drift": max_drift,
        "reasons": dict(reasons),
        "samples": samples,
    }


def render_stats(summary):
    lines = [
        "总轮数: %d" % summary.get("total", 0),
        "通过: %d" % summary.get("passed", 0),
        "拒绝: %d" % summary.get("rejected", 0),
        "已回写: %d" % summary.get("corrected", 0),
        "最大绝对偏差: %.2f" % summary.get("max_abs_drift", 0.0),
    ]
    reasons = summary.get("reasons") or {}
    if reasons:
        lines.append("拒绝原因分布:")
        for key, value in reasons.items():
            lines.append("  %s: %d" % (key, value))
    return "\n".join(lines)
