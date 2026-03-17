"""
Rotas de utilidades para o sistema
"""
from flask import Blueprint, jsonify
from app.auth import jwt_required_custom
import tkinter as tk
from tkinter import filedialog
import threading
import logging
from hardware_optimizer import HardwareOptimizer

logger = logging.getLogger(__name__)
utils_bp = Blueprint('utils', __name__)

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
