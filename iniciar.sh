#!/bin/bash
# Transcritor de Áudios - Script de Inicialização (Linux/Mac)

echo "========================================"
echo "  Transcritor de Áudios - Inicializador"
echo "========================================"
echo ""

# Verificar se Python está instalado
if ! command -v python3 &> /dev/null; then
    echo "[ERRO] Python 3 não encontrado!"
    echo "Instale em: https://www.python.org/"
    exit 1
fi

# Verificar se venv existe
if [ ! -d "venv" ]; then
    echo "[INFO] Criando ambiente virtual..."
    python3 -m venv venv
    echo "[OK] Ambiente virtual criado!"
    echo ""
fi

# Ativar ambiente
source venv/bin/activate

# Verificar e instalar dependências
echo "[INFO] Verificando dependências..."
if ! python3 -m pip show flask &> /dev/null; then
    echo "[INFO] Instalando dependências (primeira vez)..."
    pip install -r requirements.txt
    if [ $? -ne 0 ]; then
        echo "[ERRO] Erro ao instalar dependências!"
        exit 1
    fi
    echo "[OK] Dependências instaladas!"
    echo ""
else
    if ! python3 -m pip show waitress &> /dev/null; then
        echo "[INFO] Atualizando dependências (waitress)..."
        pip install -r requirements.txt
        if [ $? -ne 0 ]; then
            echo "[ERRO] Erro ao instalar dependências!"
            exit 1
        fi
        echo "[OK] Dependências atualizadas!"
        echo ""
    fi
fi

# Iniciar a aplicação
echo "[INFO] Iniciando servidor..."
echo ""
echo "========================================"
echo "  Servidor rodando em:"
echo "  http://localhost:8000"
echo "========================================"
echo ""
echo "Pressione CTRL+C para parar"
echo ""

python3 run_prod.py
