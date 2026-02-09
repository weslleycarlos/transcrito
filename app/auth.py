"""
Decoradores e utilitários para autenticação JWT
"""
from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.models import User, db


def jwt_required_custom(fn):
    """Decorator customizado que verifica JWT e carrega o usuário"""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        current_user_id = int(get_jwt_identity())  # Converter de string para int
        current_user = db.session.get(User, current_user_id)
        
        if not current_user or not current_user.is_active:
            return jsonify({"error": "Usuário não encontrado ou inativo"}), 401
        
        return fn(current_user, *args, **kwargs)
    return wrapper


def get_current_user():
    """Retorna o usuário atual baseado no JWT"""
    try:
        verify_jwt_in_request()
        current_user_id = int(get_jwt_identity())  # Converter de string para int
        return db.session.get(User, current_user_id)
    except:
        return None
