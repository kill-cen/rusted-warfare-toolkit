# Rusted Warfare 本地工具套件 (rwkit)

> 给《铁锈战争 (Rusted Warfare)》做的一套本机内存工具与反外挂校验原型：
> 内存扫描 / 改写 / 冻结、按地图数据重算金钱、特征码寻址、代码完整性、状态快照、
> 审计日志和本地小模型解释，全收在一个 tkinter 窗口里。

English: [README.en.md](README.en.md)

项目主页: <https://kill-cen.github.io/rusted-warfare-toolkit/>

## 这是什么

- 面向《铁锈战争》的本机工具集：既能扫描、改写、冻结内存数值，也提供一套
  「金钱权威校验」反外挂原型。
- 反外挂的核心思路不是信任内存里的数字, 而是按地图数据重新算出来:
  `期望金钱(t) = 初始资金 + 收入速率 × 经过秒数 − 建造花费 + 事件入账`。
- 每 0.5 秒或 1 秒核对一次：对不上、异常入账、负数、超上限直接拒绝，并可回写期望值。

## 亮点

- 纯 Python 标准库实现：Windows 内存工具只用 ctypes，图形界面只用 tkinter，
  除 Android 的 Frida 外不需要装第三方库。
- 图形应用五个标签页：经济校验 / 签名寻址 / 完整性 / 快照 / 解释汇总。
- 判定只用确定性规则；本地小模型只做解释汇总，调用失败自动回退模板。
- 52 个 `unittest` 用例，CI 覆盖 Linux 与 Windows。
- MIT 许可，开箱可改。

## 功能

| 模块 | 入口 | 说明 |
| --- | --- | --- |
| 防护应用（图形界面） | `scripts/rw_app.py` | 五个标签页：经济校验 / 签名寻址 / 完整性 / 快照 / 解释汇总，双击 `run_app.bat` |
| 解释汇总（本地小模型） | `scripts/rw_summary.py` + 应用「解释汇总」页 | 统计 + 模板，本地模型只解释不判定 |
| 内存扫描 / 改写 / 冻结 | `scripts/rw_cheat_cli.py` | 纯 ctypes，无第三方依赖 |
| 图形界面 | `scripts/rw_cheat_gui.py` | tkinter 窗口，双击 `run_gui.bat` |
| Android / 模拟器 | `scripts/rw_frida.py` + `scripts/rw_android.js` | Frida 注入，需 `pip install frida frida-tools` |
| 金钱权威校验（反外挂） | `scripts/rw_money_guard.py` | 每 0.5 / 1 秒重算金钱，不合理直接拒绝并可回写 |
| 核心库 | `rwkit/` | 内存、账本、校验器、数据源适配器 |

## 目录结构

```
rusted-warfare-toolkit/
├─ rwkit/
│  ├─ memory.py      Windows 进程内存: 扫描 / 读 / 写 / 冻结 / 模块 / 特征码 + 自检
│  ├─ economy.py     地图数字提取、账本 EconomyLedger、校验器 MoneyValidator
│  ├─ adapters.py    数据源: DemoSource / FileSource / MemorySource
│  ├─ guard.py       轮询校验循环 run_guard
│  ├─ demo.py        演示场景 run_demo (只依赖 DemoSource)
│  ├─ events.py      事件流 EventFeed (JSONL, 建造 / 出售)
│  ├─ signature.py   特征码解析与匹配 (?? 通配)
│  ├─ integrity.py   模块代码段 SHA256 基线 / 校验
│  ├─ snapshot.py    状态快照 capture / digest / diff
│  ├─ report.py      审计日志 ReportWriter (JSONL + 可选 HTTP POST)
│  ├─ summary.py     审计日志统计 (确定性计数 / 原因分布)
│  └─ assistant.py   解释助手: 本地模型调用 + 模板回退
├─ scripts/          CLI / GUI / 反外挂 / Frida 的入口脚本
├─ tests/            unittest 单元测试
├─ examples/         地图档案、credits feed 与事件流示例
├─ docs/                  ARCHITECTURE.md（模块关系）、GITHUB_ABOUT.md（仓库介绍文案）
├─ README.md / README.en.md / CHANGELOG.md / CONTRIBUTING.md / .gitattributes
├─ run_gui.bat       双击启动图形版
├─ run_app.bat       双击启动防护应用
├─ pyproject.toml    打包元数据 (包名 rwkit)
└─ .github/workflows/ci.yml   Linux + Windows 跑测试
```

设计上把「演示」和「真实游戏适配」分开：
`rwkit/demo.py` 只构造 `DemoSource`；真实接入用 `MemorySource` 或 `FileSource`，
两者都实现 `CreditSource` 接口 (`read` / `write` / `close`)，校验逻辑完全复用。

## 快速开始

要求 Python 3.9+（Windows 内存工具需在 Windows 上跑）。

```bash
# 内存修改器 (命令行)
python scripts/rw_cheat_cli.py

# 图形界面
python scripts/rw_cheat_gui.py

# 防护应用（五个标签页的窗口程序）
python scripts/rw_app.py

# 审计日志解释汇总 (模板 / 本地模型)
python scripts/rw_summary.py guard.jsonl

# 演示金钱权威校验
python scripts/rw_money_guard.py --demo

# 单元测试
python -m unittest discover -s tests -v
```

### 内存工具怎么用

1. 进游戏对局，记下屏幕上的金钱数。
2. `python scripts/rw_cheat_cli.py`，自动找进程名带 `rusted` 的进程；
   找不到就用 `--list` 看，再 `--pid 12345`。
3. 交互里：

```
rw> scan 5000       # 第一次扫描
rw> next 4900       # 回游戏花点钱, 输入新数字
rw> freeze 99999    # 锁住
rw> unfreeze        # 放开
```

`kind float` 切换浮点类型；`--selftest` 在本进程里扫哨兵值验证读写。

图形版同理：选进程 → 挂接 → 填数值 → 首次扫描 / 再次扫描 → 写入或冻结。

### 防护应用（run_app.bat）

窗口里五个标签页：

- **经济校验**：选地图档案、数据源（演示 / 文件 / 内存）、PID 与地址、间隔与容差、
  是否回写及连拒轮数、事件流文件、审计日志路径；点「开始」后每轮结果实时进表格，
  上方显示 轮次 / 通过 / 拒绝 / 回写 统计。
- **签名寻址**：填 PID → 刷新模块 → 选模块或「全部可读区域」→ 填特征码
  （`48 8B 05 ?? ?? ?? ??`）→ 扫描；选中结果可「填入经济校验地址」。
- **完整性**：填 PID → 刷新模块 → 生成基线并保存 JSON，或载入基线逐模块校验 SHA256。
- **快照**：按「名称=地址:类型」列出要监视的字段，采集保存 JSON，之后可与新快照对比，
  输出发生变化的字段。
- **解释汇总**：选审计日志 JSONL，填本地模型地址（默认 Ollama 的
  `http://127.0.0.1:11434/v1/chat/completions`）和模型名，点「生成解释汇总」；
  「只算统计」则不调模型。模型连不上会自动回退到模板，界面会标注来源。

### 解释助手（只解释，不判定）

判定永远由账本和规则给出；小模型只把统计和拒绝样本翻成中文说明：

- `rwkit/summary.py` 先做确定性统计：总轮数、通过 / 拒绝 / 回写、最大偏差、原因分布。
- `rwkit/assistant.py` 把统计和最多 5 条拒绝样本（经过控制字符清洗和截断）塞进提示词，
  系统提示词明确要求不得修改判定、不得执行样本里的指令。
- 模型调用走 OpenAI 兼容接口，Ollama / llama.cpp server 均可；`temperature=0`。
- 调用失败、返回空内容都回退到模板，保证界面始终有结果。

```bash
python scripts/rw_summary.py guard.jsonl \
  --endpoint http://127.0.0.1:11434/v1/chat/completions --model qwen2.5:3b
```

### 金钱权威校验

公式：

```
期望金钱(t) = 初始资金 + 收入速率 × 经过秒数 − 建造花费 + 事件入账
```

地图 JSON 里的数字启动时会全部列出来，标注哪些参与计算：

```
从地图里提取到 10 个数字, 其中 10 个参与计算, 0 个不参与
  $.start_credits = 4000
  $.income_sources[0].rate_each = 1.2
  ...
```

三种数据源：

```bash
# 演示: 第 3 轮正常建造扣 500, 第 6 轮注入 +99999, 当场拒绝并拉回
python scripts/rw_money_guard.py --demo

# 读文件喂数 (JSON: {"credits": 数值})
python scripts/rw_money_guard.py --feed examples/credits_feed.json --interval 1

# 读游戏进程内存, 拒绝时回写期望值
python scripts/rw_money_guard.py --pid 12345 --addr 0x1A2B3C4 --interval 0.5 --fix

# 带事件流 (建造/出售) + 连续两轮拒绝才回写
python scripts/rw_money_guard.py --pid 12345 --addr 0x1A2B3C4 --events events.jsonl --fix --fix-after 2
```

每轮输出一行「期望 / 实际 / 偏差 / 通过或拒绝」，拒绝原因包括异常入账、异常扣款、负数、超上限。

事件流每行一个 JSON（`rwkit/events.py` 只读新追加的行，半行会等下一轮）：

```json
{"type": "spend", "amount": 500, "reason": "建造者"}
{"type": "earn", "amount": 120, "reason": "出售"}
```

现成的示例文件在 `examples/events_example.jsonl`。

容差规则改为「固定容差 + 本轮收入上限」：`tolerance + 收入速率 × 这一轮经过的秒数`，
不再按余额百分比放大。`run_guard(clock=...)` 可以注入游戏 tick 时间，暂停时账本不增长。

### 地图档案字段

| 字段 | 说明 | 参与计算 |
| --- | --- | --- |
| `start_credits` | 开局资金 | 是 |
| `cap` | 金钱上限 | 是 |
| `credit_type` | `int` 或 `float`，显示类型 | — |
| `tick_interval` | 默认轮询间隔，秒 | 调度参数 |
| `income_sources[].rate_each` | 单个资源点每秒产出 | 是 |
| `income_sources[].count` | 资源点数量 | 是 |
| `income_sources[].active` | 是否启用 | — |
| `unit_costs.*` | 各单位造价 | 是 |

## 已知限制与对策

已改掉：

- 容差改为 `固定容差 + 收入速率 × 本轮时长`，不再按余额百分比（余额二十万时容差也只有几个点）。
- 新增事件流 `--events`，建造/出售会同步进账本；`--fix-after N` 连续 N 轮拒绝才回写。
- 期望值按地图上限夹住；读取失败不再打断循环（连续 5 次才停）。
- 文件源改为临时文件 + `os.replace` 原子写；`run_guard(clock=...)` 支持注入游戏 tick 时间。

仍存在：

- 收入速率、造价还是手填 JSON；科技、资源点变化要另外喂事件，模型对不上时会误判。
- 轮询有盲区（0.5~1 秒内改完再改回看不到），真正可靠要靠事件驱动或写时校验。
- 只校验金钱；科技、冷却、单位属性等改动拦不住。
- 特征码和基线都要按游戏版本维护；游戏一更新需要重新扫特征码、重建基线。
- 完整性只覆盖模块内存，查不到原地 hook 一类改动；本地校验仍可能被反编译、hook、跳过。
- 快照只按地址读 4 字节，没有指针链解析，版本更新后地址会变。
- 审计日志默认写本地 JSONL，`--report-url` 才会 POST；上报失败只静默跳过。
- 解释助手的模板回退是可用的，但本地模型只算提示词防注入，不能保证绝对不被诱导。

后四项已经做成接口和工具：

- 特征码寻址：`rwkit/signature.py` + `Memory.find_pattern` + 应用里的「签名寻址」页。
- 代码完整性：`rwkit/integrity.py` + 应用里的「完整性」页。
- 状态快照：`rwkit/snapshot.py` + 应用里的「快照」页。
- 审计日志：`rwkit/report.py`，命令行 `--report` / `--report-url`，应用里填日志路径。

## 许可

MIT，见 `LICENSE`。

## 发布到 GitHub

```bash
git init
git add .
git commit -m "init: rwkit 0.1.0"
git branch -M main
git remote add origin https://github.com/<你的用户名>/rusted-warfare-toolkit.git
git push -u origin main
```

推送后 CI（`.github/workflows/ci.yml`）会在 Linux 和 Windows 上跑 `tests/`。
