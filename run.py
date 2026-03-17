#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Sistema de Transcrição de Áudios
Suporta SQLite (dev) e PostgreSQL (prod)
"""

import os
import sys
import logging
from pathlib import Path

# Adiciona o diretório raiz ao path
sys.path.insert(0, str(Path(__file__).parent))

from app import create_app
from config import HOST, PORT, DEBUG, IS_PRODUCTION, ENV

# Configuração de logging
logging.basicConfig(
    level=logging.INFO if not DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

import socket
import webview
from threading import Thread

def find_free_port():
    """Encontra uma porta livre no sistema"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]

def run_flask(app, host, port):
    """Inicia o servidor Flask em uma thread separada"""
    app.run(host=host, port=port, debug=False, threaded=True, use_reloader=False)

if __name__ == '__main__':
    try:
        logger.info(f"Ambiente: {ENV}")
        logger.info(f"Modo Produção: {IS_PRODUCTION}")
        
        # Encontrar porta livre para evitar conflitos
        flask_port = find_free_port()
        flask_host = '127.0.0.1'
        
        app = create_app()
        
        logger.info(f"Iniciando servidor interno na porta {flask_port}")
        
        # Iniciar Flask em segundo plano
        flask_thread = Thread(target=run_flask, args=(app, flask_host, flask_port))
        flask_thread.daemon = True
        flask_thread.start()
        
        # Criar janela Desktop
        logger.info("Abrindo janela do Transcrito...")
        window = webview.create_window(
            'Transcrito', 
            f'http://{flask_host}:{flask_port}',
            width=1200,
            height=800,
            min_size=(1000, 700)
        )
        
        # Iniciar a interface gráfica (bloqueia aqui até fechar a janela)
        webview.start()
        
        logger.info("Aplicação encerrada")
        sys.exit(0)
        
    except Exception as e:
        logger.error(f"Erro ao iniciar Transcrito: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        sys.exit(1)
