"""
Decoradores e utilitários para autenticação JWT
"""
from functools import wraps
from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from app.models import User, db


def jwt_required_custom(fn):
    """Decorator customizado que sempre usa o usuário padrão local"""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        # Sempre injeta o usuário ID 1 (padrão local)
        current_user = db.session.get(User, 1)
        
        # Se não existir, tenta criar ou pega o primeiro disponível
        if not current_user:
            current_user = User.query.first()
            
        if not current_user:
            return jsonify({"error": "Nenhum usuário configurado no sistema"}), 401
        
        return fn(current_user, *args, **kwargs)
    return wrapper


def get_current_user():
    """Retorna o usuário padrão local"""
    return db.session.get(User, 1) or User.query.first()
