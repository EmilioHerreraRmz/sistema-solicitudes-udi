@echo off
rem Doble clic: levanta Docker, base de datos, API y frontend, y abre la app en el navegador.
title TTR - Iniciando
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0iniciar.ps1"
if errorlevel 1 (
    echo.
    echo No se pudo iniciar. Revisa el mensaje de arriba.
    pause
    exit /b 1
)
timeout /t 5 >nul
