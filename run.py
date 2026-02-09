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

if __name__ == '__main__':
    try:
        logger.info(f"Ambiente: {ENV}")
        logger.info(f"Modo Produção: {IS_PRODUCTION}")
        logger.info(f"Debug: {DEBUG}")
        
        app = create_app()
        
        logger.info(f"Iniciando servidor em http://{HOST}:{PORT}")
        logger.info("Pressione CTRL+C para parar")
        logger.info(f"Acesse: http://localhost:{PORT}")
        
        if not IS_PRODUCTION and DEBUG:
            logger.warning("⚠️  AVISO: Debug mode está ativo. NÃO use em produção!")
        
        app.run(host=HOST, port=PORT, debug=DEBUG, threaded=True)
        
    except Exception as e:
        logger.error(f"Erro ao iniciar aplicação: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        sys.exit(1)
