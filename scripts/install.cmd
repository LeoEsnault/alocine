@echo off
setlocal
where py.exe >nul 2>&1
if errorlevel 1 goto check_python
py -3 -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto run_py

:check_python
where python.exe >nul 2>&1
if errorlevel 1 goto check_installed
python -c "import sys; sys.exit(sys.version_info < (3,11))" >nul 2>&1
if not errorlevel 1 goto run_python

:check_installed
set "PYTHON=%LocalAppData%\Programs\Python\Python312\python.exe"
if not exist "%PYTHON%" set "PYTHON=%ProgramFiles%\Python312\python.exe"
if exist "%PYTHON%" goto run_absolute

where winget.exe >nul 2>&1
if errorlevel 1 goto missing_winget
echo Installation de Python 3.12...
winget install --exact --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
if errorlevel 1 exit /b 1
set "PYTHON=%LocalAppData%\Programs\Python\Python312\python.exe"
if not exist "%PYTHON%" set "PYTHON=%ProgramFiles%\Python312\python.exe"
if not exist "%PYTHON%" goto missing_python

:run_absolute
"%PYTHON%" "%~dp0install_autostart.py" %*
exit /b %errorlevel%

:run_py
py -3 "%~dp0install_autostart.py" %*
exit /b %errorlevel%

:run_python
python "%~dp0install_autostart.py" %*
exit /b %errorlevel%

:missing_winget
echo winget est necessaire pour installer Python. Installez App Installer puis recommencez. >&2
exit /b 1

:missing_python
echo Python reste introuvable apres installation. Ouvrez un nouveau terminal et recommencez. >&2
exit /b 1
