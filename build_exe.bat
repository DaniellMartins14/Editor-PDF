@echo off
echo Instalando dependencias...
py -m pip install -r requirements.txt
py -m pip install pyinstaller
if errorlevel 1 (
  echo Falha na instalacao.
  pause
  exit /b 1
)
echo.
echo Gerando executavel...
pyinstaller --onefile --windowed --name PDFManagerLocal app.py
echo.
echo Pronto. O EXE esta na pasta dist.
pause
