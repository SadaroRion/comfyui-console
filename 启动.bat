@echo off
chcp 65001 >nul
title ComfyUI 控制台
cd /d "%~dp0projects"
echo 正在启动 ComfyUI 控制台 ...
echo   地址: http://127.0.0.1:8766/
echo   记得先启动 ComfyUI（默认 8188 端口）
echo.
start "" http://127.0.0.1:8766/
python -m uvicorn app:app --host 127.0.0.1 --port 8766
if errorlevel 1 (
  echo.
  echo [启动失败] 没找到 python，或者依赖没装。
  echo   1) 确认 Python 3.10+ 已安装并加入 PATH
  echo   2) 装依赖: pip install fastapi uvicorn python-multipart
  echo   3) 也可以用完整路径指定解释器，例如:
  echo      "C:\Path\To\python.exe" -m uvicorn app:app --host 127.0.0.1 --port 8766
)
pause
