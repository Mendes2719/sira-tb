@echo off
rem Sobe o SIRA-TB: instala o que faltar, prepara o banco e abre o sistema.
rem Pode dar dois cliques neste arquivo. O trabalho todo esta em iniciar.py.
cd /d "%~dp0"

rem O "py" e o lancador que vem com o Python do python.org; o "python" pode
rem ser o atalho da Microsoft Store, que so abre a loja.
set "PYTHON="
where py >nul 2>nul && set "PYTHON=py -3"
if not defined PYTHON where python >nul 2>nul && set "PYTHON=python"
if not defined PYTHON (
    echo.
    echo  Python nao encontrado. Instale o Python 3.12 em https://www.python.org/downloads/
    echo  e marque a opcao "Add python.exe to PATH" na primeira tela da instalacao.
    echo.
    pause
    exit /b 1
)

%PYTHON% iniciar.py %*
if errorlevel 1 pause
