@echo off
REM ============================================================
REM  A股量化预测 - 每日自动运行脚本
REM
REM  用法：在 Windows 任务计划程序中创建任务，
REM       触发器设为每个交易日 15:30，操作指向此批处理文件。
REM
REM  任务计划程序设置步骤：
REM  1. Win+R → taskschd.msc → 创建基本任务
REM  2. 名称: "A股量化预测"
REM  3. 触发器: 每天 15:30
REM  4. 操作: 启动程序 → 浏览选择此 bat 文件
REM  5. 条件: 取消"仅当使用交流电源时启动"
REM  6. 设置: 勾选"如果失败则每隔1分钟重试一次，最多3次"
REM ============================================================

cd /d "%~dp0"

REM 如果使用虚拟环境，取消下面一行的注释并修改路径
REM call ..\venv\Scripts\activate.bat

python live_signal.py >> results\daily_run.log 2>&1

REM 保留最近30天的日志
REM powershell -Command "Get-Content results\daily_run.log -Tail 5000 | Set-Content results\daily_run.log"
