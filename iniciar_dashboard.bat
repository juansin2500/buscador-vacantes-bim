@echo off
REM ============================================================================
REM Inicia el Dashboard Local de Vacantes BIM en http://127.0.0.1:5050
REM ============================================================================
cd /d "%~dp0"
echo Iniciando BIM Career Radar en http://127.0.0.1:5050 ...
echo Presiona Ctrl+C en esta ventana para detener el servidor.
".venv\Scripts\python.exe" "app.py"
pause
