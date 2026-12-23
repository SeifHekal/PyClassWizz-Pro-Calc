@echo off
setlocal

if not exist ".venv" (
    python -m venv .venv
)
call .venv\Scripts\activate.bat

python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller

echo Running core engine unit tests...
python -m unittest discover -s tests -v
if errorlevel 1 (
    echo Unit tests failed. Aborting build.
    exit /b 1
)

echo Building standalone PyClassWizPro.exe...
pyinstaller --noconfirm --clean PyClassWizPro.spec
if errorlevel 1 (
    echo PyInstaller build failed.
    exit /b 1
)

echo.
echo Build complete! Executable is at: dist\PyClassWizPro.exe
endlocal