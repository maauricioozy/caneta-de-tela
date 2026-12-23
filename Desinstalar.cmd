@echo off
setlocal
title Caneta de tela
if not exist "%~dp0scripts\desinstalar.ps1" goto falta
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\desinstalar.ps1" %*
set "CODIGO=%ERRORLEVEL%"
goto fim
:falta
echo Este desinstalador precisa dos outros arquivos do ZIP.
echo Se a Caneta ainda aparece no Menu Iniciar, abra "Desinstalar a Caneta de tela" por ele.
set "CODIGO=1"
:fim
echo.
pause
exit /b %CODIGO%
