@echo off
title Uninstall Previous Modules - Personal and Family Expense Tracker
cd /d "%~dp0"
echo ===============================================================
echo   Uninstall Previous Modules - Personal and Family Expense Tracker
echo ===============================================================
echo.

if not "%~1"=="" (
    python uninstall_modules.py %*
    if %ERRORLEVEL% neq 0 (
        echo.
        echo [ERROR] Uninstaller exited with error code %ERRORLEVEL%.
        pause
        exit /b %ERRORLEVEL%
    )
    echo.
    echo [SUCCESS] Requested uninstall cleanup completed.
    exit /b 0
)

python uninstall_modules.py
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Uninstaller failed with error code %ERRORLEVEL%.
    echo.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo Your AppData database and settings were preserved.
echo.
set "REMOVE_DEPS="
set /p REMOVE_DEPS="Also uninstall Python dependency packages from requirements.txt? [y/N]: "
if /I "%REMOVE_DEPS%"=="y" (
    echo.
    python uninstall_modules.py --uninstall-deps
)

echo.
echo [SUCCESS] Previous app modules uninstalled cleanly.
echo.
pause
