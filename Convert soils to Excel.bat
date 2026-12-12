@echo off
rem Double-click this file (Windows). It asks for a folder of .soil / .xml files and
rem writes Excel versions plus soil_summary.xlsx into a "converted" folder inside it.
rem Keep this file in the Watbal2026 folder, beside soil_to_xlsx.py.
cd /d "%~dp0"
set "FOLDER=%~1"
if "%FOLDER%"=="" for /f "usebackq delims=" %%F in (`powershell -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; $d = New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description = 'Choose the folder that holds your .soil files'; if ($d.ShowDialog() -eq 'OK') { $d.SelectedPath }"`) do set "FOLDER=%%F"
if "%FOLDER%"=="" (echo No folder chosen. Nothing done. & pause & exit /b)
python -c "import openpyxl" 2>nul || python -m pip install --user openpyxl
echo Converting soils in: %FOLDER%
echo.
python soil_to_xlsx.py "%FOLDER%" -o "%FOLDER%\converted"
echo.
echo Results are in: %FOLDER%\converted
explorer "%FOLDER%\converted"
pause
