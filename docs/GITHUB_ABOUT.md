# GitHub 仓库介绍

复制下面这些内容填到仓库页面即可。

## About 短描述（GitHub 右侧 About 栏）

```
《铁锈战争》本机工具套件：内存扫描 / 改写 / 冻结 + 按地图重算金钱的反外挂校验原型，
带 tkinter 图形应用（经济校验 / 签名寻址 / 完整性 / 快照 / 解释汇总）。
```

英文版：

```
Local toolkit for Rusted Warfare: memory scanner/editor plus an economy-integrity
anti-cheat prototype with a Tkinter app.
```

## Topics 标签

```
rusted-warfare
game-toolkit
memory-scanner
anti-cheat
economy-validation
python
tkinter
ctypes
windows
frida
```

## 项目简介（长版，可放在 README 顶部或发布帖里）

Rusted Warfare 本地工具套件（rwkit）是一套面向《铁锈战争 (Rusted Warfare)》的
Python 工具集，同时覆盖「改」和「防」两侧：

- 内存工具：Windows 下基于 ctypes 的进程内存扫描、候选缩小、改写与冻结，
  带命令行交互和 tkinter 图形界面；Android / 模拟器提供 Frida 脚本。
- 经济权威校验：把「屏幕上显示的金钱」从「信任内存里的数字」改成
  「按地图数据和事件重新算出来」，每 0.5 秒或 1 秒核对一次，
  异常入账、异常扣款、负数、超上限直接拒绝，可按轮次回写期望值。
- 防护工具：模块枚举与特征码寻址、模块代码段 SHA256 基线校验、
  指定地址字段的状态快照与对比、JSONL 审计日志（可选 HTTP POST）。
- 解释助手：对审计日志做确定性统计，再交给可选的本地小模型（OpenAI 兼容接口）翻成中文说明；
  模型只解释、不判定，调用失败自动回退模板。
- 图形应用：五个标签页把上面这些功能装进一个窗口，双击 `run_app.bat` 就能开。

技术上只用 Python 标准库（Frida 除外）：ctypes、tkinter、unittest、urllib；
52 个单元测试，GitHub Actions 在 Ubuntu 和 Windows 上跑，MIT 许可。

## 适合谁

- 想研究《铁锈战争》内存结构、练手游戏工具开发的开发者。
- 想给自制对战 / 联机服加一层经济校验的服主或 mod 作者。
- 想了解「确定性规则 + 本地小模型解释」分层设计的同学。

## 快速入口

- 图形应用：`python scripts/rw_app.py`（或 `run_app.bat`）
- 内存修改器：`python scripts/rw_cheat_cli.py` / `scripts/rw_cheat_gui.py`
- 反外挂演示：`python scripts/rw_money_guard.py --demo`
- 日志解释汇总：`python scripts/rw_summary.py guard.jsonl`
- 单元测试：`python -m unittest discover -s tests -v`
