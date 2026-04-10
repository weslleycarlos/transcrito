#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Sistema de Transcrição de Áudios
Suporta SQLite (dev) e PostgreSQL (prod)
"""

import os
import sys
import multiprocessing
import logging
import socket
import time
import traceback
from pathlib import Path
from threading import Thread

# ── Forcar UTF-8 no stdout/stderr (Windows frozen nao tem console) ────────
if sys.stdout is None or not hasattr(sys.stdout, 'fileno'):
    sys.stdout = open(os.devnull, 'w', encoding='utf-8')
else:
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        try:
            sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', errors='replace', closefd=False)
        except Exception:
            sys.stdout = open(os.devnull, 'w', encoding='utf-8')

if sys.stderr is None or not hasattr(sys.stderr, 'fileno'):
    sys.stderr = open(os.devnull, 'w', encoding='utf-8')
else:
    try:
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        try:
            sys.stderr = open(sys.stderr.fileno(), mode='w', encoding='utf-8', errors='replace', closefd=False)
        except Exception:
            sys.stderr = open(os.devnull, 'w', encoding='utf-8')

# Adiciona o diretório raiz ao path
sys.path.insert(0, str(Path(__file__).parent))

# ── Logging: arquivo + console (quando disponível) ────────────────────────
from config import IS_FROZEN, EXE_DIR, DEBUG, IS_PRODUCTION, ENV

LOG_FILE = EXE_DIR / "transcrito.log" if IS_FROZEN else Path(__file__).parent / "transcrito.log"
logging.basicConfig(
    level=logging.INFO if not DEBUG else logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(str(LOG_FILE), encoding='utf-8'),
        logging.StreamHandler(sys.stdout),
    ]
)
logger = logging.getLogger(__name__)

import webview

# ── Splash Screen HTML ────────────────────────────────────────────────────
SPLASH_HTML = """
<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    font-family: 'Segoe UI', Tahoma, sans-serif;
    background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
    color: #e0e0e0;
    display: flex; flex-direction: column;
    align-items: center; justify-content: center;
    height: 100vh; overflow: hidden;
  }
  .logo { font-size: 2.4rem; font-weight: 700; color: #fff; margin-bottom: 8px; }
  .logo span { color: #4fc3f7; }
  .subtitle { font-size: 0.85rem; color: #90a4ae; margin-bottom: 36px; }
  .spinner {
    width: 48px; height: 48px; border: 4px solid rgba(255,255,255,0.1);
    border-top-color: #4fc3f7; border-radius: 50%;
    animation: spin 0.8s linear infinite; margin-bottom: 28px;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
  #status {
    font-size: 0.95rem; color: #b0bec5; text-align: center;
    min-height: 1.4em; transition: opacity 0.3s;
  }
  #log-area {
    margin-top: 24px; width: 80%; max-height: 120px;
    overflow-y: auto; font-family: 'Consolas', monospace;
    font-size: 0.75rem; color: #607d8b; text-align: left;
    padding: 8px 12px; background: rgba(0,0,0,0.25); border-radius: 8px;
  }
  .error-text { color: #ef5350 !important; font-weight: 600; }
  #error-box {
    display: none; margin-top: 18px; padding: 16px 20px;
    background: rgba(239,83,80,0.12); border: 1px solid #ef5350;
    border-radius: 8px; width: 80%; max-height: 200px; overflow-y: auto;
    font-family: 'Consolas', monospace; font-size: 0.78rem; color: #ef9a9a;
    white-space: pre-wrap; word-break: break-word;
  }
</style>
</head>
<body>
  <div class="logo">Transcri<span>to</span></div>
  <div class="subtitle">Sistema de Transcrição de Áudios</div>
  <div class="spinner" id="spinner"></div>
  <div id="status">Iniciando...</div>
  <div id="log-area"></div>
  <div id="error-box"></div>
<script>
  function setStatus(msg) {
    document.getElementById('status').textContent = msg;
  }
  function addLog(msg) {
    var el = document.getElementById('log-area');
    el.textContent += msg + '\\n';
    el.scrollTop = el.scrollHeight;
  }
  function showError(msg) {
    document.getElementById('spinner').style.display = 'none';
    document.getElementById('status').classList.add('error-text');
    document.getElementById('status').textContent = 'Ocorreu um erro ao iniciar';
    var box = document.getElementById('error-box');
    box.style.display = 'block';
    box.textContent = msg;
  }
</script>
</body>
</html>
"""


def find_free_port():
    """Encontra uma porta livre no sistema"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('', 0))
        return s.getsockname()[1]


def run_flask(app, host, port):
    """Inicia o servidor Flask em uma thread separada"""
    app.run(host=host, port=port, debug=False, threaded=True, use_reloader=False)


def _splash_log(window, msg):
    """Atualiza status e log na splash screen"""
    logger.info(msg)
    try:
        safe = msg.replace("'", "\\'").replace("\n", "\\n")
        window.evaluate_js(f"addLog('{safe}')")
    except Exception:
        pass


def _splash_status(window, msg):
    """Atualiza a linha principal de status"""
    try:
        safe = msg.replace("'", "\\'")
        window.evaluate_js(f"setStatus('{safe}')")
    except Exception:
        pass


def _splash_error(window, msg):
    """Exibe erro na splash"""
    logger.error(msg)
    try:
        safe = msg.replace("'", "\\'").replace("\n", "\\n")
        window.evaluate_js(f"showError('{safe}')")
    except Exception:
        pass


def wait_for_server(host, port, timeout=30):
    """Aguarda o servidor Flask ficar pronto"""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.3)
    return False


def startup_sequence(window):
    """Executa toda a inicialização em background e redireciona a splash quando pronto"""
    try:
        flask_host = '127.0.0.1'
        flask_port = find_free_port()

        # ── 1. Criar app Flask ──
        _splash_status(window, "Configurando aplicação...")
        _splash_log(window, f"Ambiente: {ENV} | Produção: {IS_PRODUCTION}")

        _splash_log(window, "Criando aplicação Flask...")
        from app import create_app
        app = create_app()
        _splash_log(window, "[OK] Aplicacao criada")

        # ── 2. Iniciar servidor ──
        _splash_status(window, "Iniciando servidor interno...")
        _splash_log(window, f"Porta: {flask_port}")
        flask_thread = Thread(target=run_flask, args=(app, flask_host, flask_port))
        flask_thread.daemon = True
        flask_thread.start()

        _splash_log(window, "Aguardando servidor ficar pronto...")
        if not wait_for_server(flask_host, flask_port, timeout=30):
            _splash_error(window, "Timeout: servidor não respondeu em 30s.\nVerifique o log: " + str(LOG_FILE))
            return

        _splash_log(window, "[OK] Servidor pronto")

        # ── 3. Redirecionar para o app ──
        _splash_status(window, "Abrindo Transcrito...")
        time.sleep(0.5)

        url = f'http://{flask_host}:{flask_port}'
        _splash_log(window, f"Navegando para {url}")

        # Redimensionar janela para o tamanho do app
        window.resize(1200, 800)
        window.load_url(url)

        logger.info("Transcrito iniciado com sucesso")

    except Exception as e:
        error_msg = traceback.format_exc()
        _splash_error(window, f"{str(e)}\n\n{error_msg}\n\nLog salvo em: {LOG_FILE}")


if __name__ == '__main__':
    # CRITICO: necessario para ProcessPoolExecutor funcionar em executaveis frozen
    multiprocessing.freeze_support()

    class JsApi:
        """API Python exposta ao JavaScript via window.pywebview.api"""

        def export_txt(self, text, filename):
            """Abre diálogo de salvar e escreve o texto como .txt"""
            try:
                import tkinter as tk
                from tkinter import filedialog
                root = tk.Tk()
                root.withdraw()
                root.attributes('-topmost', True)
                path = filedialog.asksaveasfilename(
                    defaultextension='.txt',
                    initialfile=filename,
                    filetypes=[('Texto', '*.txt'), ('Todos os arquivos', '*.*')]
                )
                root.destroy()
                if path:
                    with open(path, 'w', encoding='utf-8') as f:
                        f.write(text)
                    return {'ok': True, 'path': path}
                return {'ok': False}
            except Exception as e:
                logger.error(f'export_txt error: {e}')
                return {'ok': False, 'error': str(e)}

    try:
        logger.info(f"Ambiente: {ENV}")
        logger.info(f"Modo Produ\xe7\xe3o: {IS_PRODUCTION}")
        logger.info(f"Log file: {LOG_FILE}")

        # Criar janela splash imediatamente (resizable=True para permitir redimensionar depois)
        window = webview.create_window(
            'Transcrito',
            html=SPLASH_HTML,
            js_api=JsApi(),
            width=600,
            height=420,
            resizable=True,
            frameless=False,
            min_size=(600, 420),
        )

        # Iniciar webview – startup_sequence roda assim que a janela carregar
        webview.start(startup_sequence, window, debug=DEBUG, gui='edgechromium')

        logger.info("Aplicação encerrada")
        sys.exit(0)

    except Exception as e:
        logger.error(f"Erro fatal: {str(e)}")
        logger.error(traceback.format_exc())
        # Último recurso: mostrar erro em caixa de diálogo do sistema
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                f"Erro ao iniciar Transcrito:\n\n{str(e)}\n\nLog: {LOG_FILE}",
                "Transcrito - Erro",
                0x10  # MB_ICONERROR
            )
        except Exception:
            pass
        sys.exit(1)
