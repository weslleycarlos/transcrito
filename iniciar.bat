@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo ========================================
echo   Transcritor de Audios - Inicializador
echo ========================================
echo.

REM Verificar se Python esta instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado!
    echo Instale Python em: https://www.python.org/
    pause
    exit /b 1
)

REM Verificar se venv existe
if not exist "venv" (
    echo [INFO] Criando ambiente virtual...
    python -m venv venv
    echo [OK] Ambiente virtual criado!
    echo.
)

REM Ativar ambiente
call venv\Scripts\activate.bat

REM Verificar e instalar dependencias
echo [INFO] Verificando dependencias...
pip show flask >nul 2>&1
if errorlevel 1 (
    echo [INFO] Instalando dependencias (primeira vez)...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERRO] Erro ao instalar dependencias!
        pause
        exit /b 1
    )
    echo [OK] Dependencias instaladas!
    echo.
) else (
    pip show waitress >nul 2>&1
    if errorlevel 1 (
        echo [INFO] Atualizando dependencias (waitress)...
        pip install -r requirements.txt
        if errorlevel 1 (
            echo [ERRO] Erro ao instalar dependencias!
            pause
            exit /b 1
        )
        echo [OK] Dependencias atualizadas!
        echo.
    )
)

REM Iniciar a aplicacao
echo [INFO] Iniciando servidor...
echo.
echo ========================================
echo   Servidor rodando em:
echo   http://localhost:8000
echo ========================================
echo.
echo Pressione CTRL+C para parar
echo.

python run_prod.py

pause
