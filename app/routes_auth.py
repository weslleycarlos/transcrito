"""
Rotas de autenticação (login, registro, etc)
"""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, get_jwt_identity
from app.models import db, User
from app.auth import jwt_required_custom
import logging

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/register', methods=['POST'])
def register():
    """Registra um novo usuário"""
    try:
        data = request.get_json()
        
        # Validação
        required_fields = ['username', 'email', 'password']
        for field in required_fields:
            if not data.get(field):
                return jsonify({"error": f"Campo obrigatório: {field}"}), 400
        
        username = data['username'].strip()
        email = data['email'].strip().lower()
        password = data['password']
        full_name = data.get('full_name', '').strip()
        
        # Validações básicas
        if len(username) < 3:
            return jsonify({"error": "Username deve ter no mínimo 3 caracteres"}), 400
        
        if len(password) < 6:
            return jsonify({"error": "Senha deve ter no mínimo 6 caracteres"}), 400
        
        # Verifica se usuário já existe
        if User.query.filter_by(username=username).first():
            return jsonify({"error": "Username já está em uso"}), 409
        
        if User.query.filter_by(email=email).first():
            return jsonify({"error": "Email já está em uso"}), 409
        
        # Criar usuário
        user = User(
            username=username,
            email=email,
            full_name=full_name
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        logger.info(f"Novo usuário registrado: {username}")
        
        return jsonify({
            "message": "Usuário criado com sucesso",
            "user": user.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Erro no registro: {str(e)}")
        return jsonify({"error": "Erro ao criar usuário"}), 500


@auth_bp.route('/login', methods=['POST'])
def login():
    """Faz login e retorna token JWT"""
    try:
        data = request.get_json()
        
        username_or_email = data.get('username', '').strip()
        password = data.get('password', '')
        
        if not username_or_email or not password:
            return jsonify({"error": "Username/email e senha são obrigatórios"}), 400
        
        # Buscar por username ou email
        user = User.query.filter(
            (User.username == username_or_email) | 
            (User.email == username_or_email.lower())
        ).first()
        
        if not user or not user.check_password(password):
            return jsonify({"error": "Credenciais inválidas"}), 401
        
        if not user.is_active:
            return jsonify({"error": "Usuário inativo"}), 401
        
        # Gerar token (identity deve ser string)
        access_token = create_access_token(identity=str(user.id))
        
        logger.info(f"Login bem-sucedido: {user.username}")
        
        return jsonify({
            "access_token": access_token,
            "user": user.to_dict()
        }), 200
        
    except Exception as e:
        logger.error(f"Erro no login: {str(e)}")
        return jsonify({"error": "Erro ao fazer login"}), 500


@auth_bp.route('/me', methods=['GET'])
@jwt_required_custom
def get_current_user_info(current_user):
    """Retorna informações do usuário atual"""
    return jsonify(current_user.to_dict()), 200


@auth_bp.route('/change-password', methods=['POST'])
@jwt_required_custom
def change_password(current_user):
    """Altera a senha do usuário"""
    try:
        data = request.get_json()
        
        old_password = data.get('old_password', '')
        new_password = data.get('new_password', '')
        
        if not old_password or not new_password:
            return jsonify({"error": "Senhas antigas e nova são obrigatórias"}), 400
        
        if not current_user.check_password(old_password):
            return jsonify({"error": "Senha antiga incorreta"}), 401
        
        if len(new_password) < 6:
            return jsonify({"error": "Nova senha deve ter no mínimo 6 caracteres"}), 400
        
        current_user.set_password(new_password)
        db.session.commit()
        
        logger.info(f"Senha alterada: {current_user.username}")
        
        return jsonify({"message": "Senha alterada com sucesso"}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Erro ao alterar senha: {str(e)}")
        return jsonify({"error": "Erro ao alterar senha"}), 500
