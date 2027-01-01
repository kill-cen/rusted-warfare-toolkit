# 参与贡献

## 开发环境

- Python 3.9 及以上。
- 内存相关功能需要 Windows；`economy` / `guard` / `snapshot` / `signature` / `assistant`
  等纯逻辑模块跨平台。
- Android 相关需要 `pip install frida frida-tools`（可选）。

## 运行测试

```bash
python -m unittest discover -s tests -v
```

Windows 上 `tests/test_memory.py` 会跑内存自检，其余用例在 Linux / macOS 也能跑。

## 目录约定

- `rwkit/` 只放可复用库代码，不写入口逻辑。
- `scripts/` 放入口脚本，头部把仓库根目录加进 `sys.path`。
- `tests/` 放入 `unittest` 用例，每个新功能至少补一个测试。
- `examples/` 放示例地图与 feed 文件。

## 设计约定

- 判定逻辑只依赖确定性计算，不得调用模型；模型只出现在 `rwkit/assistant.py`，且只做解释。
- 新增数据源请实现 `CreditSource` 接口（`read` / `write` / `close`）。
- 轮询与回写相关的新参数请通过 `run_guard(...)` 的关键字参数传入，保持向后兼容。
- 本地模型调用走 OpenAI 兼容接口；失败必须回退到模板，不能让界面卡死。

## 提交前检查

- 测试全部通过。
- 不要提交 `__pycache__/`、`.tmp_tests/`、`dist/`、`guard.log` 等生成物。
- README、CHANGELOG 同步更新。
