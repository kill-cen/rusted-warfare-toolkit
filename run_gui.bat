@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
set "PY="
for %%C in (py python python3) do (
    if not defined PY (
        %%C -c "import tkinter" >nul 2>nul && set "PY=%%C"
    )
)
if not defined PY (
    echo 没找到带 tkinter 的 Python 3, 请先安装 Python 3 再运行.
    pause
    exit /b 1
)
start "" %PY% "%~dp0scripts\rw_cheat_gui.py"
