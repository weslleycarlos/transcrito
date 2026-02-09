"""
Rotas de gerenciamento de projetos
"""
from flask import Blueprint, request, jsonify
from pathlib import Path
from app.models import db, Project, Transcription, get_frequent_terms
from app.auth import jwt_required_custom
from config import SUPPORTED_FORMATS
import logging
import os

logger = logging.getLogger(__name__)

projects_bp = Blueprint('projects', __name__)


@projects_bp.route('/', methods=['GET'])
@jwt_required_custom
def get_projects(current_user):
    """Lista todos os projetos do usuário"""
    try:
        include_stats = request.args.get('include_stats', 'false').lower() == 'true'
        
        projects = current_user.projects.filter_by(is_active=True).all()
        
        return jsonify([p.to_dict(include_stats=include_stats) for p in projects]), 200
        
    except Exception as e:
        logger.error(f"Erro ao listar projetos: {str(e)}")
        return jsonify({"error": "Erro ao listar projetos"}), 500


@projects_bp.route('/', methods=['POST'])
@jwt_required_custom
def create_project(current_user):
    """Cria um novo projeto"""
    try:
        data = request.get_json()
        
        name = data.get('name', '').strip()
        description = data.get('description', '').strip()
        audio_directory = data.get('audio_directory', '').strip()
        
        if not name:
            return jsonify({"error": "Nome do projeto é obrigatório"}), 400
        
        if not audio_directory:
            return jsonify({"error": "Diretório de áudios é obrigatório"}), 400
        
        # Validar se o diretório existe
        audio_path = Path(audio_directory)
        if not audio_path.exists():
            try:
                audio_path.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                return jsonify({"error": f"Não foi possível criar o diretório: {str(e)}"}), 400
        
        if not audio_path.is_dir():
            return jsonify({"error": "O caminho especificado não é um diretório"}), 400
        
        # Criar projeto
        project = Project(
            name=name,
            description=description,
            audio_directory=str(audio_path.resolve()),
            user_id=current_user.id
        )
        
        db.session.add(project)
        db.session.commit()
        
        logger.info(f"Projeto criado: {name} (user: {current_user.username})")
        
        return jsonify(project.to_dict()), 201
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Erro ao criar projeto: {str(e)}")
        return jsonify({"error": "Erro ao criar projeto"}), 500


@projects_bp.route('/<int:project_id>', methods=['GET'])
@jwt_required_custom
def get_project(current_user, project_id):
    """Obtém detalhes de um projeto"""
    try:
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        return jsonify(project.to_dict(include_stats=True)), 200
        
    except Exception as e:
        logger.error(f"Erro ao obter projeto: {str(e)}")
        return jsonify({"error": "Erro ao obter projeto"}), 500


@projects_bp.route('/<int:project_id>', methods=['PUT'])
@jwt_required_custom
def update_project(current_user, project_id):
    """Atualiza um projeto"""
    try:
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        data = request.get_json()
        
        if 'name' in data:
            name = data['name'].strip()
            if name:
                project.name = name
        
        if 'description' in data:
            project.description = data['description'].strip()
        
        if 'audio_directory' in data:
            audio_directory = data['audio_directory'].strip()
            if audio_directory:
                audio_path = Path(audio_directory)
                if not audio_path.exists():
                    return jsonify({"error": "Diretório não existe"}), 400
                project.audio_directory = str(audio_path.resolve())
        
        db.session.commit()
        
        logger.info(f"Projeto atualizado: {project.name} (id: {project_id})")
        
        return jsonify(project.to_dict()), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Erro ao atualizar projeto: {str(e)}")
        return jsonify({"error": "Erro ao atualizar projeto"}), 500


@projects_bp.route('/<int:project_id>', methods=['DELETE'])
@jwt_required_custom
def delete_project(current_user, project_id):
    """Deleta um projeto (soft delete)"""
    try:
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        delete_files = request.args.get('delete_files', 'false').lower() == 'true'
        
        if delete_files:
            # Deletar arquivos físicos
            for t in project.transcriptions:
                file_path = Path(project.audio_directory) / t.filename
                if file_path.exists():
                    try:
                        os.remove(file_path)
                    except Exception as e:
                        logger.error(f"Erro ao deletar arquivo {t.filename}: {str(e)}")
        
        # Soft delete
        project.is_active = False
        db.session.commit()
        
        logger.info(f"Projeto deletado: {project.name} (id: {project_id})")
        
        return jsonify({"message": "Projeto deletado com sucesso"}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Erro ao deletar projeto: {str(e)}")
        return jsonify({"error": "Erro ao deletar projeto"}), 500


@projects_bp.route('/<int:project_id>/transcriptions', methods=['GET'])
@jwt_required_custom
def get_project_transcriptions(current_user, project_id):
    """Lista transcrições de um projeto"""
    try:
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        transcriptions = project.transcriptions.order_by(
            Transcription.created_at.desc()
        ).all()
        
        return jsonify([t.to_dict() for t in transcriptions]), 200
        
    except Exception as e:
        logger.error(f"Erro ao listar transcrições: {str(e)}")
        return jsonify({"error": "Erro ao listar transcrições"}), 500


@projects_bp.route('/<int:project_id>/stats', methods=['GET'])
@jwt_required_custom
def get_project_stats(current_user, project_id):
    """Obtém estatísticas de um projeto"""
    try:
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        return jsonify(project.get_stats()), 200
        
    except Exception as e:
        logger.error(f"Erro ao obter estatísticas: {str(e)}")
        return jsonify({"error": "Erro ao obter estatísticas"}), 500


@projects_bp.route('/<int:project_id>/frequent-terms', methods=['GET'])
@jwt_required_custom
def get_project_frequent_terms(current_user, project_id):
    """Obtém termos frequentes de um projeto"""
    try:
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        limit = request.args.get('limit', 20, type=int)
        terms = get_frequent_terms(project_id, limit)
        
        return jsonify([{"term": term, "count": count} for term, count in terms]), 200
        
    except Exception as e:
        logger.error(f"Erro ao obter termos frequentes: {str(e)}")
        return jsonify({"error": "Erro ao obter termos frequentes"}), 500


@projects_bp.route('/<int:project_id>/scan', methods=['POST'])
@jwt_required_custom
def scan_project_directory(current_user, project_id):
    """Escaneia diretório do projeto em busca de novos arquivos"""
    try:
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        audio_dir = Path(project.audio_directory)
        if not audio_dir.exists():
            return jsonify({"error": "Diretório de áudios não existe"}), 400
        
        # Obter arquivos já cadastrados
        existing = {t.filename for t in project.transcriptions}
        
        # Escanear novos arquivos
        pending_files = []
        for file_path in audio_dir.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_FORMATS:
                if file_path.name not in existing:
                    pending_files.append({
                        'filename': file_path.name,
                        'size': file_path.stat().st_size
                    })
        
        return jsonify({
            "pending_count": len(pending_files),
            "pending_files": pending_files[:50],  # Primeiros 50
            "total_existing": len(existing)
        }), 200
        
    except Exception as e:
        logger.error(f"Erro ao escanear diretório: {str(e)}")
        return jsonify({"error": "Erro ao escanear diretório"}), 500
