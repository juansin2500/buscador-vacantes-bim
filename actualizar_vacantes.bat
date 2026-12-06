@echo off
REM ============================================================================
REM Actualizacion silenciosa de vacantes BIM / Arquitectura (sin ventanas)
REM Listo para programar diariamente en el Programador de Tareas de Windows.
REM Los registros quedan en: logs\scraper.log
REM ============================================================================
cd /d "%~dp0"

if exist ".venv\Scripts\pythonw.exe" (
    ".venv\Scripts\pythonw.exe" "scraper.py"
) else (
    ".venv\Scripts\python.exe" "scraper.py"
)
