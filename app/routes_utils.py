"""
Rotas de utilidades para o sistema
"""
from flask import Blueprint, jsonify, request
from app.auth import jwt_required_custom
import tkinter as tk
from tkinter import filedialog
import threading
import logging
import json
import os
from hardware_optimizer import HardwareOptimizer

logger = logging.getLogger(__name__)
utils_bp = Blueprint('utils', __name__)

# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def _get_config_path():
    from config import EXE_DIR
    return EXE_DIR / "transcrito_config.json"

def _load_config():
    path = _get_config_path()
    if path.exists():
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def _save_config(data: dict):
    path = _get_config_path()
    try:
        existing = _load_config()
        existing.update(data)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        logger.error(f"Erro ao salvar config: {e}")
        return False


def _open_folder_dialog(result_dict):
    """Abre o diálogo de seleção de pasta em uma thread separada"""
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        folder_path = filedialog.askdirectory()
        root.destroy()
        result_dict['path'] = folder_path
    except Exception as e:
        logger.error(f"Erro ao abrir diálogo de pasta: {str(e)}")
        result_dict['error'] = str(e)

@utils_bp.route('/browse-folder', methods=['GET'])
@jwt_required_custom
def browse_folder(current_user):
    """Abre um diálogo do sistema para selecionar uma pasta (apenas local)"""
    result = {'path': None}
    thread = threading.Thread(target=_open_folder_dialog, args=(result,))
    thread.start()
    thread.join()
    
    if result.get('error'):
        return jsonify({"error": result['error']}), 500
        
    return jsonify({"path": result['path']}), 200

@utils_bp.route('/hardware-info', methods=['GET'])
@jwt_required_custom
def hardware_info(current_user):
    """Retorna informações do hardware atual"""
    optimizer = HardwareOptimizer()
    stats = optimizer.get_system_stats()
    return jsonify(stats), 200

@utils_bp.route('/config', methods=['GET'])
@jwt_required_custom
def get_config(current_user):
    """Retorna configurações persistidas + recomendações de hardware"""
    from config import WHISPER_MODEL_FAST, WHISPER_MODEL_QUALITY
    from hardware_optimizer import HardwareOptimizer
    rec = HardwareOptimizer.recommend_settings()
    cfg = _load_config()
    return jsonify({
        "model_fast": cfg.get("model_fast", WHISPER_MODEL_FAST),
        "model_quality": cfg.get("model_quality", WHISPER_MODEL_QUALITY),
        "recommended_fast": rec.get("fast_model", "small"),
        "recommended_quality": rec.get("quality_model", "medium"),
        "first_run": not cfg.get("setup_done", False),
    }), 200

@utils_bp.route('/config', methods=['POST'])
@jwt_required_custom
def save_config(current_user):
    """Salva configurações de modelo"""
    data = request.get_json() or {}
    allowed = {"model_fast", "model_quality", "setup_done"}
    payload = {k: v for k, v in data.items() if k in allowed}
    if not payload:
        return jsonify({"error": "Nenhum campo válido"}), 400

    # Validar valores de modelo
    valid_models = {"tiny", "base", "small", "medium", "large", "large-v2", "large-v3"}
    for key in ("model_fast", "model_quality"):
        if key in payload and payload[key] not in valid_models:
            return jsonify({"error": f"Modelo inválido: {payload[key]}"}), 400

    if _save_config(payload):
        # Atualizar config em memória se modelos mudaram
        if "model_fast" in payload or "model_quality" in payload:
            import config as cfg_module
            if "model_fast" in payload:
                cfg_module.WHISPER_MODEL_FAST = payload["model_fast"]
            if "model_quality" in payload:
                cfg_module.WHISPER_MODEL_QUALITY = payload["model_quality"]
            # Forçar recriação do transcriber com novos modelos
            import app.transcriber as trans_module
            if trans_module._transcriber_instance is not None:
                trans_module._transcriber_instance.model_fast_name = cfg_module.WHISPER_MODEL_FAST
                trans_module._transcriber_instance.model_quality_name = cfg_module.WHISPER_MODEL_QUALITY
                trans_module._transcriber_instance.model_fast = None
                trans_module._transcriber_instance.model_quality = None
        return jsonify({"ok": True}), 200
    return jsonify({"error": "Erro ao salvar"}), 500
