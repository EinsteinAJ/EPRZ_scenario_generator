@echo off
setlocal
cd /d "%~dp0"

python -m PyInstaller --noconfirm --clean --onefile --windowed --icon "%~dp0generator.ico" --add-data "%~dp0generator.ico;." --name EPRZ_Scenario_Generator --distpath "%~dp0exe" --workpath "%~dp0build" --specpath "%~dp0build" "%~dp0generator.py"
if errorlevel 1 exit /b 1

echo Built: "%~dp0exe\EPRZ_Scenario_Generator.exe"
