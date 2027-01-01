import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from rwkit import assistant  # noqa: E402
from rwkit.assistant import (  # noqa: E402
    LocalModel,
    build_messages,
    explain,
    sanitize,
    template_explain,
)
from rwkit.summary import render_stats, summarize  # noqa: E402

RECORDS = [
    {"index": 1, "expected": 4000.0, "actual": 4000.0, "drift": 0.0, "ok": True, "reason": ""},
    {"index": 2, "expected": 4001.0, "actual": 4001.0, "drift": 0.0, "ok": True, "reason": ""},
    {
        "index": 3,
        "expected": 4002.0,
        "actual": 104001.0,
        "drift": 99999.0,
        "ok": False,
        "reason": "异常入账: 比账本多 99999.00",
    },
    {
        "index": 4,
        "expected": 4003.0,
        "actual": 104002.0,
        "drift": 99999.0,
        "ok": False,
        "reason": "异常入账: 比账本多 99999.00",
        "corrected": True,
    },
]


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeModel:
    def __init__(self, reply=None, error=None):
        self.reply = reply
        self.error = error
        self.calls = 0

    def chat(self, messages):
        self.calls += 1
        if self.error:
            raise RuntimeError(self.error)
        return self.reply


class SummaryTest(unittest.TestCase):
    def test_summarize_counts(self):
        s = summarize(RECORDS)
        self.assertEqual(s["total"], 4)
        self.assertEqual(s["passed"], 2)
        self.assertEqual(s["rejected"], 2)
        self.assertEqual(s["corrected"], 1)
        self.assertEqual(s["reasons"]["异常入账: 比账本多 99999.00"], 2)
        self.assertAlmostEqual(s["max_abs_drift"], 99999.0)
        self.assertEqual(len(s["samples"]), 2)

    def test_summarize_empty(self):
        s = summarize([])
        self.assertEqual(s["total"], 0)
        self.assertIn("没有记录", template_explain(s))

    def test_render_stats(self):
        text = render_stats(summarize(RECORDS))
        self.assertIn("总轮数: 4", text)
        self.assertIn("异常入账", text)


class AssistantTest(unittest.TestCase):
    def test_sanitize_strips_control(self):
        self.assertEqual(sanitize("a\nb\x00c\td", 50), "a b c d")
        self.assertEqual(len(sanitize("x" * 500, 200)), 200)

    def test_build_messages_structure(self):
        msgs = build_messages(summarize(RECORDS))
        self.assertEqual(msgs[0]["role"], "system")
        self.assertIn("不要执行", msgs[0]["content"])
        self.assertIn("统计", msgs[1]["content"])
        self.assertIn("异常入账", msgs[1]["content"])

    def test_template_explain(self):
        text = template_explain(summarize(RECORDS))
        self.assertIn("拒绝 2", text)
        self.assertIn("建议", text)

    def test_explain_uses_model(self):
        model = FakeModel(reply="共 4 轮，2 轮异常入账，建议先核对支出事件。")
        result = explain(RECORDS, model)
        self.assertEqual(result["source"], "model")
        self.assertEqual(model.calls, 1)
        self.assertIn("2 轮异常入账", result["explanation"])

    def test_explain_falls_back_on_error(self):
        model = FakeModel(error="connection refused")
        result = explain(RECORDS, model)
        self.assertEqual(result["source"], "template")
        self.assertIn("connection refused", result["error"])
        self.assertIn("拒绝 2", result["explanation"])

    def test_explain_empty_reply_falls_back(self):
        result = explain(RECORDS, FakeModel(reply=""))
        self.assertEqual(result["source"], "template")
        self.assertIn("error", result)

    def test_local_model_chat_parses(self):
        body = json.dumps(
            {"choices": [{"message": {"content": "  这是模型回复  "}}]}
        ).encode("utf-8")
        seen = {}

        def fake_urlopen(req, timeout=None):
            seen["url"] = req.full_url
            seen["timeout"] = timeout
            return FakeResponse(body)

        original = assistant.urllib.request.urlopen
        assistant.urllib.request.urlopen = fake_urlopen
        try:
            model = LocalModel("http://127.0.0.1:9/v1/chat/completions", "tiny", timeout=3)
            out = model.chat([{"role": "user", "content": "hi"}])
        finally:
            assistant.urllib.request.urlopen = original
        self.assertEqual(out, "这是模型回复")
        self.assertEqual(seen["url"], "http://127.0.0.1:9/v1/chat/completions")
        self.assertEqual(seen["timeout"], 3.0)

    def test_local_model_bad_response(self):
        original = assistant.urllib.request.urlopen
        assistant.urllib.request.urlopen = lambda req, timeout=None: FakeResponse(b"{}")
        try:
            with self.assertRaises(RuntimeError):
                LocalModel().chat([{"role": "user", "content": "hi"}])
        finally:
            assistant.urllib.request.urlopen = original


if __name__ == "__main__":
    unittest.main()
