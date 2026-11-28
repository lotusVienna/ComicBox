@echo off
setlocal
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --clean --onefile --windowed --name ComicBox --icon "assets\comicbox.ico" --add-data "assets\comicbox.png;assets" --add-data "assets\comicbox.ico;assets" --collect-all PIL run.py
echo.
echo Build complete: dist\ComicBox.exe
echo To create the installer, install Inno Setup 6 and run:
echo   ISCC installer\ComicBox.iss
pause
