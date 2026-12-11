@echo off
rem Doble clic: apaga API, frontend, base de datos y correo (los datos se conservan).
title TTR - Cerrando
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0iniciar.ps1" -Detener
timeout /t 5 >nul
