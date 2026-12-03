@echo off
title Personal and Family Expense Tracker
cd /d "%~dp0"
if exist "dist\PersonalExpenseTracker.exe" (
    start "" "dist\PersonalExpenseTracker.exe"
) else if exist "dist\PersonalExpenseTracker\PersonalExpenseTracker.exe" (
    start "" "dist\PersonalExpenseTracker\PersonalExpenseTracker.exe"
) else (
    start "" pythonw main.py
)
exit

