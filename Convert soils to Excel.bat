@echo off
rem Double-click (Windows). Converts every .soil, .xml or .xlsx soil file in the "data" folder beside
rem this file; results go to data\converted. If "data" holds no soil files, it asks for a folder.
cd /d "%~dp0"
set "FOLDER=%~1"
if "%FOLDER%"=="" if exist "data\*.soil" set "FOLDER=%~dp0data"
if "%FOLDER%"=="" if exist "data\*.xml" set "FOLDER=%~dp0data"
if "%FOLDER%"=="" if exist "data\*.xlsx" set "FOLDER=%~dp0data"
if "%FOLDER%"=="" for /f "usebackq delims=" %%F in (`powershell -NoProfile -Command "Add-Type -AssemblyName System.Windows.Forms; $d = New-Object System.Windows.Forms.FolderBrowserDialog; $d.Description = 'No soil files in the data folder. Choose a folder of soil files'; if ($d.ShowDialog() -eq 'OK') { $d.SelectedPath }"`) do set "FOLDER=%%F"
if "%FOLDER%"=="" (echo No folder chosen. Nothing done. & pause & exit /b)
python -c "import openpyxl" 2>nul || python -m pip install --user openpyxl
echo Converting soils in: %FOLDER%
echo.
python soil_to_xlsx.py "%FOLDER%" -o "%FOLDER%\converted"
echo.
echo Results are in: %FOLDER%\converted
explorer "%FOLDER%\converted"
pause
