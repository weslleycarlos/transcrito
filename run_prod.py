#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Servidor de producao local com Waitress
"""

import os
import sys
import logging
from pathlib import Path

# Adiciona o diretorio raiz ao path
sys.path.insert(0, str(Path(__file__).parent))

from app import create_app
from config import HOST, PORT, DEBUG, ENV

logging.basicConfig(
    level=logging.INFO if not DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    try:
        app = create_app()
        threads = int(os.environ.get('WAITRESS_THREADS', '6'))

        logger.info(f"Ambiente: {ENV}")
        logger.info(f"Debug: {DEBUG}")
        logger.info(f"Iniciando Waitress em http://{HOST}:{PORT}")
        logger.info(f"Threads: {threads}")
        logger.info("Pressione CTRL+C para parar")

        from waitress import serve
        serve(app, host=HOST, port=PORT, threads=threads)
    except Exception as e:
        logger.error(f"Erro ao iniciar aplicacao: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        sys.exit(1)


if __name__ == '__main__':
    main()
