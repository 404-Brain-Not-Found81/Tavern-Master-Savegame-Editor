@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if not errorlevel 1 (
    py -3 -c "import sys, tkinter; assert sys.version_info >= (3, 8)" >nul 2>&1
    if errorlevel 1 goto python_error
    where pyw >nul 2>&1
    if not errorlevel 1 (
        start "" pyw -3 "%~dp0TavernMasterSaveTool.py"
        exit /b 0
    )
    py -3 "%~dp0TavernMasterSaveTool.py"
    exit /b %errorlevel%
)

where python >nul 2>&1
if errorlevel 1 goto python_error
python -c "import sys, tkinter; assert sys.version_info >= (3, 8)" >nul 2>&1
if errorlevel 1 goto python_error
where pythonw >nul 2>&1
if not errorlevel 1 (
    start "" pythonw "%~dp0TavernMasterSaveTool.py"
    exit /b 0
)
python "%~dp0TavernMasterSaveTool.py"
exit /b %errorlevel%

:python_error
echo Python 3.8 oder neuer mit tkinter wird benoetigt.
echo Bitte Python von python.org installieren und erneut starten.
pause
exit /b 1
