"""
Rotas de gerenciamento de projetos
"""
from flask import Blueprint, request, jsonify
from pathlib import Path
from app.models import db, Project, Transcription, get_frequent_terms
from app.auth import jwt_required_custom
from config import SUPPORTED_FORMATS
from datetime import datetime
import logging
import os

logger = logging.getLogger(__name__)

projects_bp = Blueprint('projects', __name__)


def get_all_audio_files_recursive(directories):
    """
    Obtém todos os arquivos de áudio recursivamente de múltiplos diretórios
    
    Args:
        directories: Lista de caminhos de diretórios
    
    Returns:
        Lista de Path objects dos arquivos de áudio
    """
    audio_files = []
    
    for directory in directories:
        dir_path = Path(directory)
        if not dir_path.exists():
            continue
            
        # Fazer busca recursiva
        for file_path in dir_path.rglob('*'):
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_FORMATS:
                audio_files.append(file_path)
    
    return audio_files


def get_relative_path(file_path, directories):
    """
    Calcula o caminho relativo de um arquivo em relação a um dos diretórios raiz
    
    Args:
        file_path: Path object do arquivo
        directories: Lista de diretórios raiz
    
    Returns:
        String com o caminho relativo ou apenas o nome se estiver na raiz
    """
    file_path = Path(file_path).resolve()
    
    for directory in directories:
        dir_path = Path(directory).resolve()
        try:
            # Calcular o caminho relativo
            rel_path = file_path.relative_to(dir_path)
            # Usar / na string para compatibilidade (será convertido ao salvar no banco)
            return str(rel_path).replace('\\', '/')
        except ValueError:
            # Arquivo não está neste diretório, continua para o próximo
            continue
    
    # Se não conseguir calcular relativo, retorna apenas o nome
    return file_path.name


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
        
        if 'additional_directories' in data:
            additional = data.get('additional_directories', [])
            validated_dirs = []
            for dir_path in additional:
                dir_path = dir_path.strip()
                if dir_path:
                    p = Path(dir_path)
                    if p.exists() and p.is_dir():
                        validated_dirs.append(str(p.resolve()))
            project.additional_directories = validated_dirs
        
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

        page = max(1, int(request.args.get('page', 1)))
        per_page = min(200, max(1, int(request.args.get('per_page', 50))))
        sort = request.args.get('sort', 'file_date')
        order = request.args.get('order', 'desc').lower()
        query = request.args.get('query', '').strip()
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        min_size = request.args.get('min_size')
        max_size = request.args.get('max_size')
        min_duration = request.args.get('min_duration')
        max_duration = request.args.get('max_duration')
        status = request.args.get('status')

        q = Transcription.query.filter_by(project_id=project.id)

        if query:
            q = q.filter(
                (Transcription.text.like(f'%{query}%')) |
                (Transcription.original_filename.like(f'%{query}%'))
            )

        if status:
            q = q.filter(Transcription.status == status)

        if date_from:
            try:
                dt_from = datetime.fromisoformat(date_from)
                q = q.filter(Transcription.file_date >= dt_from)
            except Exception:
                pass
        if date_to:
            try:
                dt_to = datetime.fromisoformat(date_to)
                q = q.filter(Transcription.file_date <= dt_to)
            except Exception:
                pass

        if min_size:
            q = q.filter(Transcription.file_size >= int(min_size))
        if max_size:
            q = q.filter(Transcription.file_size <= int(max_size))

        if min_duration:
            q = q.filter(Transcription.duration >= float(min_duration))
        if max_duration:
            q = q.filter(Transcription.duration <= float(max_duration))

        sort_map = {
            'file_date': Transcription.file_date,
            'created_at': Transcription.created_at,
            'file_size': Transcription.file_size,
            'duration': Transcription.duration,
            'filename': Transcription.original_filename
        }
        sort_col = sort_map.get(sort, Transcription.file_date)

        if order == 'asc':
            q = q.order_by(sort_col.asc().nullsfirst())
        else:
            q = q.order_by(sort_col.desc().nullslast())

        total = q.count()
        items = q.offset((page - 1) * per_page).limit(per_page).all()

        return jsonify({
            'items': [t.to_dict() for t in items],
            'page': page,
            'per_page': per_page,
            'total': total,
            'total_pages': max(1, (total + per_page - 1) // per_page)
        }), 200
        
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
    """Escaneia diretório do projeto em busca de novos arquivos (recursivo)"""
    try:
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        # Coletar todos os diretórios a serem escaneados
        directories_to_scan = [project.audio_directory]
        if project.additional_directories:
            directories_to_scan.extend(project.additional_directories)
        
        # Validar diretórios
        valid_directories = []
        for dir_path in directories_to_scan:
            audio_dir = Path(dir_path)
            if audio_dir.exists():
                valid_directories.append(dir_path)
        
        if not valid_directories:
            return jsonify({"error": "Nenhum diretório válido encontrado"}), 400
        
        # Obter arquivos já cadastrados
        existing = {t.filename for t in project.transcriptions}
        
        # Escanear novos arquivos recursivamente
        all_audio_files = get_all_audio_files_recursive(valid_directories)
        
        pending_files = []
        for file_path in all_audio_files:
            # Calcular caminho relativo para identificar arquivo único
            relative_path = get_relative_path(file_path, valid_directories)
            
            if relative_path not in existing:
                pending_files.append({
                    'filename': relative_path,
                    'full_path': str(file_path),
                    'size': file_path.stat().st_size
                })
        
        return jsonify({
            "pending_count": len(pending_files),
            "pending_files": pending_files[:50],  # Primeiros 50
            "total_existing": len(existing),
            "directories_scanned": valid_directories
        }), 200
        
    except Exception as e:
        logger.error(f"Erro ao escanear diretório: {str(e)}")
        return jsonify({"error": "Erro ao escanear diretório"}), 500
