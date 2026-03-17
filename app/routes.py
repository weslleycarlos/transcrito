"""
Consolidação de todas as rotas da aplicação
"""
# Importar blueprints
from app.routes_auth import auth_bp
from app.routes_projects import projects_bp
from app.routes_transcription import api_bp
from app.routes_web import web_bp
from app.routes_utils import utils_bp

# Exportar para fácil importação
__all__ = ['auth_bp', 'projects_bp', 'api_bp', 'web_bp', 'utils_bp']
