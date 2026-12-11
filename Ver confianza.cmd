@echo off
rem Doble clic: muestra la intencion y la confianza de cada mensaje del asistente.
title TTR - Confianza
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0ver_confianza.ps1" %*
echo.
pause
