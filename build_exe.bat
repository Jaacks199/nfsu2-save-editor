@echo off
title Build NFSU2 Save Editor (.exe)
set "PY_CMD=python"
where python >nul 2>nul
if errorlevel 1 (
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        set "PY_CMD=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
    ) else if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
        set "PY_CMD=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
    )
)

echo === Usando Python: %PY_CMD% ===
echo === Instalando dependencias (PySide6 e PyInstaller) ===
"%PY_CMD%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERRO] Python nao encontrado ou falha no pip. Instale o Python 3.10+ em python.org e tente novamente.
    pause
    exit /b 1
)

echo === Gerando executavel .exe ===
"%PY_CMD%" -m PyInstaller --noconfirm --onefile --windowed --add-data "car-donors.json;." --name "NFSU2-Save-Editor" gui_app.py
if errorlevel 1 (
    echo [ERRO] Falha ao gerar o executavel.
    pause
    exit /b 1
)

echo.
echo === Concluido! ===
echo Seu executavel esta em: dist\NFSU2-Save-Editor.exe
pause
