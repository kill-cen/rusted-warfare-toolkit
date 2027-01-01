# 架构说明

## 一句话

内存工具负责“看到”游戏进程；经济校验负责“重新算一遍”并决定是否拒绝；
四个防护页负责寻址、完整性、快照和日志解释；一个 tkinter 应用把它们装进窗口。

## 模块关系

```
scripts/rw_app.py ─┬─ GuardTab ────── rwkit.guard / rwkit.economy / rwkit.adapters
                   ├─ SignatureTab ── rwkit.signature / rwkit.memory
                   ├─ IntegrityTab ── rwkit.integrity / rwkit.memory
                   ├─ SnapshotTab ─── rwkit.snapshot / rwkit.memory
                   └─ AssistantTab ── rwkit.summary / rwkit.assistant
```

## 数据流

1. `MapProfile` 读地图 JSON，`extract_numbers` 把地图里的数字全部列出并标记是否参与计算。
2. `EconomyLedger` 从初始资金开始，每轮加上 `income_rate × dt`，减去事件里的花费。
3. `MoneyValidator.check(actual, dt)` 算出期望值，跟实际值比较，返回 `Verdict`。
4. `run_guard` 每轮读数据源（文件 / 内存 / 演示），把结果交给回调和日志。
5. 拒绝达到 `fix_after` 后，数据源把期望值写回去。
6. `ReportWriter` 把每轮记录写成 JSONL（可选 POST）。
7. `summary` 对日志做确定性统计；`assistant` 让本地小模型把统计和样本翻成中文说明，失败回退模板。

## 安全边界

- 判定只由 `MoneyValidator` 与 `run_guard` 产生，与模型无关。
- 模型输入只包含统计数字和至多 5 条经过清洗、截断的原因文本，system 提示禁止其修改判定或执行样本指令。
- 事件流只接受 `type` 为 `spend` / `earn` 且金额为正的条目。
- 文件源写入使用临时文件 + `os.replace`，避免读到半截 JSON。

## 平台相关

- `rwkit.memory` 仅在 Windows 可用（ctypes + `kernel32`）。
- 其他模块不依赖 Windows；导入 `rwkit.memory` 失败时不影响逻辑模块与测试（测试会自动跳过）。
