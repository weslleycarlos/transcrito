from flask import Flask, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from app.models import db, bcrypt
from config import (
    SECRET_KEY, JWT_SECRET_KEY, JWT_ACCESS_TOKEN_EXPIRES,
    SQLALCHEMY_DATABASE_URI, SQLALCHEMY_TRACK_MODIFICATIONS,
    SQLALCHEMY_ENGINE_OPTIONS, CORS_ORIGINS, DEBUG, BUNDLE_DIR
)
import logging

logger = logging.getLogger(__name__)


def create_app():
    """Factory para criar a aplicação Flask"""
    app = Flask(__name__, 
                template_folder=str(BUNDLE_DIR / 'templates'),
                static_folder=str(BUNDLE_DIR / 'static'),
                static_url_path='/static')
    
    # Configurações
    app.config['SECRET_KEY'] = SECRET_KEY
    app.config['JWT_SECRET_KEY'] = JWT_SECRET_KEY
    app.config['JWT_ACCESS_TOKEN_EXPIRES'] = JWT_ACCESS_TOKEN_EXPIRES
    app.config['JWT_TOKEN_LOCATION'] = ['headers', 'query_string']
    app.config['JWT_QUERY_STRING_NAME'] = 'access_token'
    app.config['JWT_COOKIE_CSRF_PROTECT'] = False  # Desabilita CSRF para tokens Bearer
    app.config['SQLALCHEMY_DATABASE_URI'] = SQLALCHEMY_DATABASE_URI
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = SQLALCHEMY_TRACK_MODIFICATIONS
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = SQLALCHEMY_ENGINE_OPTIONS
    
    # Extensões
    CORS(app, origins=CORS_ORIGINS)
    db.init_app(app)
    bcrypt.init_app(app)
    jwt = JWTManager(app)
    
    # Error handlers para JWT
    @jwt.invalid_token_loader
    def invalid_token_callback(error_string):
        logger.error(f"Token inválido: {error_string}")
        return jsonify({"error": "Token inválido", "details": error_string}), 422
    
    @jwt.unauthorized_loader
    def unauthorized_callback(error_string):
        logger.error(f"Token ausente: {error_string}")
        return jsonify({"error": "Token ausente", "details": error_string}), 401
    
    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        logger.error("Token expirado")
        return jsonify({"error": "Token expirado"}), 401
    
    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        logger.error("Token revogado")
        return jsonify({"error": "Token revogado"}), 401
    
    # Registrar blueprints
    from app.routes import api_bp, web_bp, auth_bp, projects_bp, utils_bp
    
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(projects_bp, url_prefix='/api/projects')
    app.register_blueprint(utils_bp, url_prefix='/api/utils')
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(web_bp)
    
    # Criar tabelas
    with app.app_context():
        db.create_all()
        _create_default_user()
    
    return app


def _create_default_user():
    """Cria um usuário padrão se não existir nenhum (apenas para desenvolvimento)"""
    from app.models import User
    
    if User.query.count() == 0:
        user = User(
            username='admin',
            email='admin@transcrito.local',
            full_name='Administrador'
        )
        user.set_password('admin123')
        db.session.add(user)
        db.session.commit()
        logger.warning("Usuario padrao criado: admin / admin123 (ALTERE A SENHA!)")
