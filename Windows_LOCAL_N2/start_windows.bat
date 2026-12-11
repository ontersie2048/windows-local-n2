@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Department N2 local server
set "LOG=%~dp0startup.log"
echo ===== Startup %date% %time% ===== > "%LOG%"
set "PYTHON_EXE="

where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(sys.version_info < (3,11))" >nul 2>nul
    if not errorlevel 1 for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON_EXE=%%P"
)
if defined PYTHON_EXE goto python_found

where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys; raise SystemExit(sys.version_info < (3,11))" >nul 2>nul
    if not errorlevel 1 for /f "delims=" %%P in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON_EXE=%%P"
)
if defined PYTHON_EXE goto python_found

echo Python 3.11 or newer was not found. Trying Windows Package Manager...
where winget >nul 2>nul
if errorlevel 1 (
    echo winget is unavailable. Install Python 3.11+ from https://www.python.org/downloads/windows/
    echo Python and winget were not found. >> "%LOG%"
    goto failed
)
winget install --id Python.Python.3.12 --exact --scope user --silent --accept-package-agreements --accept-source-agreements >> "%LOG%" 2>&1
if errorlevel 1 (
    echo Automatic Python installation failed. See startup.log.
    goto failed
)
if exist "%LocalAppData%\Programs\Python\Python312\python.exe" set "PYTHON_EXE=%LocalAppData%\Programs\Python\Python312\python.exe"
if not defined PYTHON_EXE (
    where py >nul 2>nul
    if not errorlevel 1 for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON_EXE=%%P"
)
if not defined PYTHON_EXE (
    echo Python was installed, but this window cannot find it yet.
    echo Close this window and run start_windows.bat again.
    goto failed
)

:python_found
echo Python: %PYTHON_EXE%
echo Python: %PYTHON_EXE% >> "%LOG%"
if "%TELEGRAM_BOT_TOKEN%"=="" (
    echo.
    echo Telegram notifications setup
    set /p "TELEGRAM_BOT_TOKEN=Paste your Telegram bot token: "
)
if "%TELEGRAM_BOT_TOKEN%"=="" echo No token entered. Telegram forms will not be delivered.
set "TELEGRAM_CHAT_ID=5644641627"

if not exist ".venv\Scripts\python.exe" (
    echo Creating the project environment...
    "%PYTHON_EXE%" -m venv .venv >> "%LOG%" 2>&1
    if errorlevel 1 goto failed
)
echo Installing project dependencies. The first run needs internet access...
".venv\Scripts\python.exe" -m pip install -r requirements.txt >> "%LOG%" 2>&1
if errorlevel 1 goto failed

set /a "PORT=8000+%RANDOM%"
:choose_port
netstat -ano | findstr /R /C:":%PORT% .*LISTENING" >nul
if not errorlevel 1 (
    set /a PORT+=1
    goto choose_port
)
echo Starting the website at http://127.0.0.1:%PORT%/
echo Port: %PORT% >> "%LOG%"
if exist "server.log" del "server.log"
start "Department N2 server" /b ".venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port %PORT% > "server.log" 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ready=$false; for($i=0;$i -lt 40;$i++){ try { $r=Invoke-WebRequest -UseBasicParsing http://127.0.0.1:%PORT%/ -TimeoutSec 2; if($r.StatusCode -eq 200){$ready=$true;break} } catch {}; Start-Sleep -Seconds 1 }; if($ready){ Start-Process http://127.0.0.1:%PORT%/; exit 0 } else { exit 1 }"
if errorlevel 1 goto server_failed
echo.
echo Website is ready. Keep this window open while you use it.
echo Server details are in server.log.
pause
exit /b 0

:server_failed
echo.
echo Website did not become ready. Server output:
echo.
if exist "server.log" type "server.log"
echo.
echo Check startup.log and server.log in this folder.
echo ===== Server did not become ready %date% %time% ===== >> "%LOG%"
pause
exit /b 1

:failed
echo.
echo Startup failed. This window will stay open.
echo Startup log:
echo ===== Startup failed %date% %time% ===== >> "%LOG%"
type "%LOG%"
echo.
pause
exit /b 1
