"""
Rotas web (renderização de templates)
"""
from flask import Blueprint, render_template

web_bp = Blueprint('web', __name__)


@web_bp.route('/')
def index():
    """Página principal - Login/Dashboard"""
    return render_template('index.html')


@web_bp.route('/app')
def app_page():
    """Página da aplicação (após login)"""
    return render_template('app.html')
