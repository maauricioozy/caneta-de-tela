@echo off
setlocal
title Caneta de tela
if not exist "%~dp0scripts\instalar.ps1" goto falta
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\instalar.ps1" %*
set "CODIGO=%ERRORLEVEL%"
goto fim
:falta
echo Este instalador precisa dos outros arquivos do ZIP.
echo Extraia o ZIP inteiro para uma pasta e abra o Instalar.cmd que ficar nela.
set "CODIGO=1"
:fim
echo.
pause
exit /b %CODIGO%
