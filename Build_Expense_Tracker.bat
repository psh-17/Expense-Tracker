@echo off
title Build Personal and Family Expense Tracker
cd /d "%~dp0"
echo =====================================================
echo   Building Personal and Family Expense Tracker (.exe)
echo =====================================================
echo.
echo [1/2] Uninstalling previous modules and build caches...
python uninstall_modules.py --for-build
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Failed to clean previous modules with error code %ERRORLEVEL%.
    echo.
    pause
    exit /b %ERRORLEVEL%
)
echo.
echo [2/2] Packaging new executable...
python build_exe.py
if %ERRORLEVEL% equ 0 (
    echo.
    echo [SUCCESS] Windows Single-File Executable built successfully!
    echo Location: dist\PersonalExpenseTracker.exe
    echo.
    echo You can copy this single .exe file to ANY Windows laptop/PC!
) else (
    echo.
    echo [ERROR] Build failed with error code %ERRORLEVEL%.
)
echo.
pause

