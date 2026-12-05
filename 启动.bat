@echo off
chcp 65001 >nul
title ComfyUI 控制台
cd /d "%~dp0projects"

rem ---- 找一个装了 fastapi 的 Python ----
set "PY="
if exist "%~dp0python.txt" set /p PY=<"%~dp0python.txt"
if defined PY (
  "%PY%" -c "import fastapi" >nul 2>&1 || set "PY="
)

if not defined PY (
  for %%P in ("C:\python\python-3.11.1-embed-amd64\python.exe") do (
    if not defined PY if exist %%P (
      "%%~P" -c "import fastapi" >nul 2>&1 && set "PY=%%~P"
    )
  )
)
if not defined PY (
  py -3 -c "import fastapi" >nul 2>&1 && set "PY=py -3"
)
if not defined PY (
  python -c "import fastapi" >nul 2>&1 && set "PY=python"
)

if not defined PY (
  echo.
  echo  [没找到装了 fastapi 的 Python]
  echo    试过: 项目内 python.txt / C:\python\python-3.11.1-embed-amd64 / py -3 / python
  echo    装依赖: pip install fastapi uvicorn python-multipart
  echo    或者把解释器完整路径写进 项目根目录的 python.txt
  echo.
  pause
  exit /b 1
)

echo  用解释器: %PY%
echo  地址: http://127.0.0.1:8766/
echo  记得先启动 ComfyUI（默认 8188 端口）
echo.
start "" http://127.0.0.1:8766/
%PY% -m uvicorn app:app --host 127.0.0.1 --port 8766
if errorlevel 1 (
  echo.
  echo  [启动失败] 上面有报错信息
)
pause
