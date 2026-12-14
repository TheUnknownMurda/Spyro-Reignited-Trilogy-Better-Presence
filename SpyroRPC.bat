@echo off
rem Spyro Better Presence avec une console qui montre ce qui est envoye. Ctrl+C ou fermer la fenetre efface la carte.
rem Options : --dry-run, --simulate, --dump, -v (voir README > Outils).
title Spyro Better Presence
cd /d "%~dp0"
set "PY="
rem The installed copy brings its own Python (python.org embeddable package) in .\python
if exist "%~dp0python\python.exe" set PY="%~dp0python\python.exe"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  echo Python n'est pas installe ^(ou pas dans le PATH^).
  echo Installe Python 3.10 ou plus recent depuis https://www.python.org/downloads/
  echo en cochant "Add python.exe to PATH" au debut de l'installation, puis relance ce fichier.
  echo.
  choice /c ON /m "Ouvrir la page de telechargement de Python maintenant"
  if not errorlevel 2 start "" https://www.python.org/downloads/
  pause
  exit /b 1
)
%PY% -m spyro_rpc %*
if errorlevel 1 pause
