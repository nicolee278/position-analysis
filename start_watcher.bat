@echo off
REM WebA CSV文件自动监控启动脚本
REM 监控weibo_data目录，有新CSV文件时自动导入数据库

echo ============================================
echo WebA CSV文件自动监控服务
echo ============================================
echo 功能：监控weibo_data目录，自动导入新的CSV文件到数据库
echo 按 Ctrl+C 停止监控
echo ============================================

REM 激活虚拟环境（如果存在）
if exist venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
    echo 已激活虚拟环境
) else (
    echo 未找到虚拟环境，将使用系统Python
)

REM 启动CSV监控服务
python csv_watcher.py

pause
