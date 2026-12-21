@echo off
echo Instalando dependencias...
py -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Nao foi possivel instalar as dependencias.
  pause
  exit /b 1
)
echo.
echo Iniciando PDF Manager Local...
py app.py
pause
