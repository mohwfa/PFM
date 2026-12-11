@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [1/3] Installing PyInstaller...
python -m pip install --upgrade pyinstaller || goto :err
echo [2/3] Building PersonalFinance.exe ...
python -m PyInstaller --noconfirm --onefile --windowed --name PersonalFinance --icon app.ico --add-data "app.ico;." --add-data "app.png;." expenses.py || goto :err
echo [3/3] Done: dist\PersonalFinance.exe
explorer dist
pause
exit /b 0
:err
echo Build failed. Make sure Python is installed and "Add python.exe to PATH" was checked.
pause
exit /b 1
