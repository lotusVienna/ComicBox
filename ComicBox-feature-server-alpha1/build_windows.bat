@echo off
setlocal
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
pyinstaller --noconfirm --clean --onefile --windowed --name ComicBox --icon "assets\comicbox.ico" --add-data "assets\comicbox.png;assets" --add-data "assets\comicbox.ico;assets" --add-data "assets\toolbar;assets\toolbar" --add-data "assets\sidebar;assets\sidebar" --collect-all PIL run.py
if errorlevel 1 goto failed
rem Reader uses onedir: no temporary extraction at every launch, faster CBZ/CBX double-click startup.
pyinstaller --noconfirm --clean --onedir --windowed --name ComicBoxReader --icon "assets\comicbox.ico" --add-data "assets\comicbox.png;assets" --add-data "assets\comicbox.ico;assets" --add-data "assets\toolbar;assets\toolbar" --add-data "assets\sidebar;assets\sidebar" --collect-all PIL reader_run.py
if errorlevel 1 goto failed
echo.
echo Build complete:
echo   dist\ComicBox.exe
echo   dist\ComicBoxReader\ComicBoxReader.exe
echo To create the installer, install Inno Setup 6 and run:
echo   ISCC installer\ComicBox.iss
pause
exit /b 0
:failed
echo Build failed.
pause
exit /b 1
