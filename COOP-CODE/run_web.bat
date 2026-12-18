@echo off
chcp 65001 >nul
setlocal
pushd "%~dp0"

set "PY_BIN=python"
if exist ".venv\Scripts\python.exe" (
    set "PY_BIN=.venv\Scripts\python.exe"
)

echo Dang khoi dong Web UI tai http://127.0.0.1:8000 ...
"%PY_BIN%" python\main.py web --host 127.0.0.1 --port 8000
popd
