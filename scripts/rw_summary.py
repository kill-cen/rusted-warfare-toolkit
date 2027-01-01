#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把审计日志翻成中文汇总。

默认只用本地统计 + 模板; 给 --endpoint 时调用本地 OpenAI 兼容接口生成解释,
调用失败会自动回退到模板。

用法:
    python scripts/rw_summary.py guard.jsonl
    python scripts/rw_summary.py guard.jsonl --endpoint http://127.0.0.1:11434/v1/chat/completions --model qwen2.5:3b
"""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit.assistant import LocalModel, explain  # noqa: E402
from rwkit.summary import load_records, render_stats  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="审计日志解释汇总")
    ap.add_argument("log", help="审计日志 JSONL 路径")
    ap.add_argument("--endpoint", default=None,
                    help="本地 OpenAI 兼容接口, 如 http://127.0.0.1:11434/v1/chat/completions")
    ap.add_argument("--model", default="qwen2.5:3b", help="模型名, 默认 qwen2.5:3b")
    ap.add_argument("--api-key", default="", help="本地接口一般不需要")
    args = ap.parse_args()

    try:
        records = load_records(args.log)
    except OSError as exc:
        print("读日志失败: %s" % exc)
        sys.exit(1)

    model = None
    if args.endpoint:
        model = LocalModel(args.endpoint, args.model, args.api_key)
    result = explain(records, model)

    print(render_stats(result["summary"]))
    print()
    print("解释来源:", "本地模型" if result["source"] == "model" else "模板")
    if result.get("error"):
        print("模型不可用, 已用模板替代:", result["error"])
    print()
    print(result["explanation"])


if __name__ == "__main__":
    main()
