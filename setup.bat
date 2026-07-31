@echo off
echo ============================================
echo   MCP Leads - Setup automatico
echo ============================================
echo.

REM Verificar Python
python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python no encontrado.
    echo Descarga Python 3.12 desde: https://www.python.org/downloads/
    echo IMPORTANTE: marca "Add Python to PATH" al instalar
    pause
    exit /b 1
)

echo [OK] Python encontrado
echo.

REM Crear entorno virtual
echo Creando entorno virtual...
python -m venv venv
call venv\Scripts\activate.bat

REM Instalar dependencias
echo Instalando dependencias...
pip install --upgrade pip
pip install -r requirements.txt

REM Instalar Playwright y browsers
echo Instalando Playwright + Chromium...
playwright install chromium

echo.
echo ============================================
echo   Setup completado exitosamente!
echo ============================================
echo.
echo Para iniciar el servidor MCP:
echo   venv\Scripts\activate
echo   python server.py
echo.
pause
