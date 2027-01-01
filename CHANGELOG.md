# 更新日志

## 0.1.1

打磨版本：

- 新增 `.gitattributes`：统一 LF 换行，`.bat` 保持 CRLF。
- 新增 `examples/events_example.jsonl`：事件流示例。
- 新增英文简介 `README.en.md`。
- `rw_app.py` 解释汇总页改用队列回传结果，不再在子线程里直接操作 Tk 对象。
- 版本号在 `pyproject.toml` 与 `rwkit.__version__` 同步为 0.1.1。
- 新增 GitHub Pages 项目主页 `docs/index.html`。
- 新增 Issue 模板 `.github/ISSUE_TEMPLATE/`。

## 0.1.0

首个可发布版本。

### 内存工具

- `rwkit.memory`：Windows 进程内存读写、数值扫描、改写、冻结、模块枚举、特征码扫描、自检。
- `scripts/rw_cheat_cli.py`：命令行交互扫描 / 改写 / 冻结。
- `scripts/rw_cheat_gui.py`：tkinter 图形版。
- Android / 模拟器：`scripts/rw_frida.py` + `scripts/rw_android.js`（Frida）。

### 金钱权威校验（反外挂）

- `rwkit.economy`：地图数字提取、账本 `EconomyLedger`、校验器 `MoneyValidator`。
- `rwkit.adapters`：`DemoSource` / `FileSource` / `MemorySource` 三种数据源。
- `rwkit.events`：JSONL 事件流（建造 / 出售），半行等待下一轮。
- `rwkit.guard`：轮询校验；容差 = 固定容差 + 本轮收入；`fix_after` 连拒回写；
  读失败容错；`clock` 注入；`stop_event`；`report` 回调。
- 期望值按地图上限夹住；文件源原子写。
- `rwkit.report`：审计日志 JSONL，可选 HTTP POST。

### 寻址与防护

- `rwkit.signature`：特征码解析（`??` 通配）与匹配。
- `rwkit.integrity`：模块代码段 SHA256 基线 / 校验。
- `rwkit.snapshot`：字段快照、摘要、差异对比。

### 解释助手

- `rwkit.summary`：审计日志确定性统计（轮数、通过 / 拒绝 / 回写、最大偏差、原因分布）。
- `rwkit.assistant`：本地 OpenAI 兼容接口调用（temperature=0），提示词带防注入约束，
  失败或空回复回退模板；模型只解释不判定。
- `scripts/rw_summary.py`：命令行汇总入口。

### 图形应用

- `scripts/rw_app.py`：五个标签页 —— 经济校验 / 签名寻址 / 完整性 / 快照 / 解释汇总。
- `run_app.bat`、`run_gui.bat`：双击启动。

### 测试与工程

- 52 个 `unittest` 用例，覆盖经济、校验循环、事件流、报告、特征码、完整性、快照、助手。
- GitHub Actions：Ubuntu + Windows，Python 3.9 / 3.12。
- MIT 许可、`pyproject.toml`、`.gitignore`。
