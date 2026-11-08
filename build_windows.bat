@echo off
chcp 65001 >nul
REM Сборка «Асы Неба: 1944» в один файл AcesOfTheSky1944.exe
REM Требуется Python 3.10+ (https://www.python.org/downloads/windows/)

python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :error

python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name AcesOfTheSky1944 ^
  --icon assets\icon.ico ^
  --collect-submodules aces ^
  main.py
if errorlevel 1 goto :error

echo.
echo Готово! Игра: dist\AcesOfTheSky1944.exe
pause
exit /b 0

:error
echo Ошибка сборки.
pause
exit /b 1
