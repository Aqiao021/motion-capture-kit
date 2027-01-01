@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" (
    python -c "import sys; sys.exit(sys.version_info[:2] != (3,12))" >nul 2>&1
    if errorlevel 1 (
        py -3.12 -m venv .venv || goto fail
    ) else (
        python -m venv .venv || goto fail
    )
)
if exist ".venv\installed.txt" (
    fc /b requirements.txt .venv\installed.txt >nul && goto ready
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
copy /y requirements.txt .venv\installed.txt >nul
:ready
if /i "%~1"=="--web" goto web
if /i "%~1"=="--check" goto verify
".venv\Scripts\python.exe" studio.py || goto fail
exit /b 0
:web
".venv\Scripts\python.exe" web_assets.py || goto fail
if not exist "webstudio\assets\sample.json" ".venv\Scripts\python.exe" web_studio.py --sample
".venv\Scripts\python.exe" web_studio.py || goto fail
exit /b 0
:verify
".venv\Scripts\python.exe" -m unittest -v || exit /b 1
".venv\Scripts\python.exe" check_video.py || exit /b 1
exit /b 0
:fail
echo Setup or launch failed. Check Python 3.12, network and the messages above.
if not defined CI pause
exit /b 1
