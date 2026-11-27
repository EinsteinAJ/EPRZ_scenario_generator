@echo off
setlocal
cd /d "%~dp0"

python -m PyInstaller --noconfirm --clean --onefile --windowed --name EPRZ_Scenario_Generator --distpath "%~dp0dist" --workpath "%~dp0build" --specpath "%~dp0build" "%~dp0generator.py"
if errorlevel 1 exit /b 1

echo Built: "%~dp0dist\EPRZ_Scenario_Generator.exe"
