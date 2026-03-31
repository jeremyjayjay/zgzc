@echo off
echo ========================================
echo   世界杯新闻博客 - 启动脚本
echo ========================================
echo.

echo [1/3] 检查Python环境...
python --version
if errorlevel 1 (
    echo 错误: 未找到Python，请先安装Python 3.8+
    pause
    exit /b 1
)

echo.
echo [2/3] 安装依赖...
pip install -r requirements.txt

echo.
echo [3/3] 启动服务器...
echo.
echo ========================================
echo   服务启动中...
echo   访问地址: http://localhost:5000
echo ========================================
echo.

python app.py

pause
