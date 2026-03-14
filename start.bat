@echo off
chcp 65001 > nul
echo ======================================
echo 微博回声室效应分析系统快速启动
echo ======================================

REM 1. 检查并安装依赖
echo [1/3] 正在检查依赖包...
python -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo 依赖安装失败，请检查网络连接或Python环境
    pause
    exit /b 1
)
echo 依赖包安装完成！

REM 2. 初始化数据库
echo [2/3] 正在初始化数据库...
python src/backend/database.py
if %errorlevel% neq 0 (
    echo 数据库初始化失败
    pause
    exit /b 1
)
echo 数据库初始化完成！

REM 3. 启动应用
echo [3/3] 正在启动Web应用...
echo ======================================
echo 应用正在启动，请稍候...
echo 启动完成后，打开浏览器访问：http://127.0.0.1:5000
echo ======================================
python src/frontend/app.py

if %errorlevel% neq 0 (
    echo 应用启动失败
    pause
    exit /b 1
)
