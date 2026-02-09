"""
Rotas de transcrição de áudio
"""
from flask import Blueprint, request, jsonify, send_from_directory, Response, stream_with_context
from pathlib import Path
from werkzeug.utils import secure_filename
import os
import logging
import mimetypes
import json
from config import SUPPORTED_FORMATS, MAX_FILE_SIZE
from app.models import db, Project, Transcription
from app.auth import jwt_required_custom
from app.transcriber import transcriber

logger = logging.getLogger(__name__)

api_bp = Blueprint('api', __name__)


@api_bp.route('/transcriptions/<int:transcription_id>', methods=['GET'])
@jwt_required_custom
def get_transcription(current_user, transcription_id):
    """Obtém detalhes de uma transcrição"""
    try:
        transcription = Transcription.query.join(Project).filter(
            Transcription.id == transcription_id,
            Project.user_id == current_user.id,
            Project.is_active == True
        ).first()
        
        if not transcription:
            return jsonify({"error": "Transcrição não encontrada"}), 404
        
        return jsonify(transcription.to_dict()), 200
        
    except Exception as e:
        logger.error(f"Erro ao obter transcrição: {str(e)}")
        return jsonify({"error": str(e)}), 500


@api_bp.route('/transcriptions/<int:transcription_id>', methods=['DELETE'])
@jwt_required_custom
def delete_transcription(current_user, transcription_id):
    """Deleta uma transcrição"""
    try:
        transcription = Transcription.query.join(Project).filter(
            Transcription.id == transcription_id,
            Project.user_id == current_user.id,
            Project.is_active == True
        ).first()
        
        if not transcription:
            return jsonify({"error": "Transcrição não encontrada"}), 404
        
        delete_file = request.args.get('delete_file', 'false').lower() == 'true'
        
        if delete_file:
            file_path = Path(transcription.project.audio_directory) / transcription.filename
            if file_path.exists():
                os.remove(file_path)
        
        db.session.delete(transcription)
        db.session.commit()
        
        return jsonify({"message": "Transcrição deletada com sucesso"}), 200
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Erro ao deletar transcrição: {str(e)}")
        return jsonify({"error": str(e)}), 500


@api_bp.route('/audio/<int:project_id>/<filename>', methods=['GET'])
@jwt_required_custom
def serve_audio(current_user, project_id, filename):
    """Serve arquivo de áudio com validação de segurança"""
    try:
        # Validar projeto
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        # Sanitizar filename
        safe_filename = secure_filename(filename)
        file_path = Path(project.audio_directory) / safe_filename
        
        # Validação de path traversal
        if not file_path.resolve().is_relative_to(Path(project.audio_directory).resolve()):
            return jsonify({"error": "Acesso negado"}), 403
        
        if not file_path.exists():
            return jsonify({"error": "Arquivo não encontrado"}), 404
        
        # Determinar MIME type
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if mime_type is None:
            ext = file_path.suffix.lower()
            mime_types = {
                '.opus': 'audio/opus',
                '.mp3': 'audio/mpeg',
                '.wav': 'audio/wav',
                '.m4a': 'audio/mp4',
                '.mp4a': 'audio/mp4',
                '.mpga': 'audio/mpeg',
                '.ogg': 'audio/ogg',
                '.webm': 'audio/webm'
            }
            mime_type = mime_types.get(ext, 'audio/mpeg')
        
        return send_from_directory(
            project.audio_directory,
            safe_filename,
            mimetype=mime_type
        )
        
    except Exception as e:
        logger.error(f"Erro ao servir áudio: {str(e)}")
        return jsonify({"error": str(e)}), 500


@api_bp.route('/transcriptions/<int:transcription_id>/retranscribe', methods=['POST'])
@jwt_required_custom
def retranscribe(current_user, transcription_id):
    """Re-transcreve um arquivo com modelo de melhor qualidade"""
    try:
        transcription = Transcription.query.join(Project).filter(
            Transcription.id == transcription_id,
            Project.user_id == current_user.id,
            Project.is_active == True
        ).first()
        
        if not transcription:
            return jsonify({"error": "Transcrição não encontrada"}), 404
        
        file_path = Path(transcription.project.audio_directory) / transcription.filename
        if not file_path.exists():
            return jsonify({"error": "Arquivo de áudio não encontrado"}), 404
        
        logger.info(f"Re-transcrevendo: {transcription.filename}")
        
        # Atualizar status
        transcription.status = 'processing'
        db.session.commit()
        
        # Re-transcrever com alta qualidade
        result = transcriber.transcribe(file_path, high_quality=True)
        
        transcription.text = result['text']
        transcription.status = 'completed'
        transcription.duration = result.get('duration')
        transcription.model_used = result.get('model_used')
        db.session.commit()
        
        return jsonify({
            "message": "Re-transcrição concluída",
            "transcription": transcription.to_dict()
        }), 200
        
    except Exception as e:
        if transcription:
            transcription.status = 'error'
            transcription.error_message = str(e)
            db.session.commit()
        logger.error(f"Erro na re-transcrição: {str(e)}")
        return jsonify({"error": str(e)}), 500


@api_bp.route('/projects/<int:project_id>/upload', methods=['POST'])
@jwt_required_custom
def upload_file(current_user, project_id):
    """Upload e transcrição de arquivo"""
    try:
        # Validar projeto
        project = Project.query.filter_by(
            id=project_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        
        if not project:
            return jsonify({"error": "Projeto não encontrado"}), 404
        
        if 'file' not in request.files:
            return jsonify({"error": "Nenhum arquivo enviado"}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({"error": "Nome do arquivo vazio"}), 400
        
        # Verificar formato
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in SUPPORTED_FORMATS:
            return jsonify({
                "error": f"Formato não suportado. Suportados: {', '.join(SUPPORTED_FORMATS)}"
            }), 400
        
        # Salvar arquivo
        safe_filename = secure_filename(file.filename)
        audio_dir = Path(project.audio_directory)
        audio_dir.mkdir(parents=True, exist_ok=True)
        
        file_path = audio_dir / safe_filename
        
        # Evitar sobrescrever
        counter = 1
        original_filename = safe_filename
        while file_path.exists():
            name_parts = Path(safe_filename).stem
            ext = Path(safe_filename).suffix
            safe_filename = f"{name_parts}_{counter}{ext}"
            file_path = audio_dir / safe_filename
            counter += 1
        
        file.save(str(file_path))
        file_size = os.path.getsize(file_path)
        
        # Validar tamanho
        if file_size > MAX_FILE_SIZE:
            os.remove(file_path)
            return jsonify({
                "error": f"Arquivo muito grande. Máximo: {MAX_FILE_SIZE/1024/1024:.0f}MB"
            }), 413
        
        # Criar registro
        transcription = Transcription(
            filename=safe_filename,
            original_filename=original_filename,
            status='processing',
            file_size=file_size,
            project_id=project.id
        )
        db.session.add(transcription)
        db.session.commit()
        
        # Transcrever
        try:
            result = transcriber.transcribe(file_path, high_quality=False)
            
            transcription.text = result['text']
            transcription.status = 'completed'
            transcription.duration = result.get('duration')
            transcription.model_used = result.get('model_used')
            db.session.commit()
            
            return jsonify({
                "message": "Arquivo transcrito com sucesso",
                "transcription": transcription.to_dict()
            }), 200
            
        except Exception as e:
            transcription.status = 'error'
            transcription.error_message = str(e)
            db.session.commit()
            logger.error(f"Erro na transcrição: {str(e)}")
            return jsonify({"error": f"Erro na transcrição: {str(e)}"}), 500
    
    except Exception as e:
        logger.error(f"Erro no upload: {str(e)}")
        return jsonify({"error": str(e)}), 500


@api_bp.route('/projects/<int:project_id>/batch-transcribe', methods=['GET', 'POST'])
@jwt_required_custom
def batch_transcribe_stream(current_user, project_id):
    """Transcreve múltiplos arquivos com SSE (EventSource usa GET)"""
    
    def generate():
        try:
            # Validar projeto
            project = Project.query.filter_by(
                id=project_id,
                user_id=current_user.id,
                is_active=True
            ).first()
            
            if not project:
                yield f"data: {json.dumps({'type': 'error', 'message': 'Projeto não encontrado'})}\n\n"
                return
            
            audio_dir = Path(project.audio_directory)
            if not audio_dir.exists():
                yield f"data: {json.dumps({'type': 'error', 'message': 'Diretório não existe'})}\n\n"
                return
            
            # Obter arquivos já cadastrados
            existing = {t.filename for t in project.transcriptions}
            
            # Listar arquivos pendentes
            pending_files = []
            for file_path in audio_dir.iterdir():
                if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_FORMATS:
                    if file_path.name not in existing:
                        pending_files.append(file_path)
            
            total = len(pending_files)
            
            if total == 0:
                yield f"data: {json.dumps({'type': 'complete', 'message': 'Nenhum arquivo novo'})}\n\n"
                return
            
            yield f"data: {json.dumps({'type': 'start', 'total': total})}\n\n"
            
            processed = 0
            errors = 0
            
            for i, file_path in enumerate(pending_files):
                filename = file_path.name
                current = i + 1
                
                yield f"data: {json.dumps({'type': 'processing', 'current': current, 'total': total, 'filename': filename})}\n\n"
                
                try:
                    file_size = file_path.stat().st_size
                    
                    transcription = Transcription(
                        filename=filename,
                        original_filename=filename,
                        status='processing',
                        file_size=file_size,
                        project_id=project.id
                    )
                    db.session.add(transcription)
                    db.session.commit()
                    
                    # Transcrever
                    result = transcriber.transcribe(file_path, high_quality=False)
                    
                    transcription.text = result['text']
                    transcription.status = 'completed'
                    transcription.duration = result.get('duration')
                    transcription.model_used = result.get('model_used')
                    db.session.commit()
                    
                    processed += 1
                    
                    yield f"data: {json.dumps({'type': 'success', 'current': current, 'total': total, 'filename': filename, 'processed': processed, 'errors': errors})}\n\n"
                    
                except Exception as e:
                    logger.error(f"Erro ao processar {filename}: {str(e)}")
                    if transcription:
                        transcription.status = 'error'
                        transcription.error_message = str(e)
                        db.session.commit()
                    errors += 1
                    
                    yield f"data: {json.dumps({'type': 'error_file', 'current': current, 'total': total, 'filename': filename, 'error': str(e), 'processed': processed, 'errors': errors})}\n\n"
            
            yield f"data: {json.dumps({'type': 'complete', 'processed': processed, 'errors': errors, 'total': total})}\n\n"
            
        except Exception as e:
            logger.error(f"Erro no stream: {str(e)}")
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    
    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no'
        }
    )


@api_bp.route('/search', methods=['POST'])
@jwt_required_custom
def search_transcriptions(current_user):
    """Busca transcrições do usuário"""
    try:
        data = request.get_json() or {}
        query = data.get('query', '').strip()
        project_id = data.get('project_id')
        
        # Filtrar por usuário
        q = Transcription.query.join(Project).filter(
            Project.user_id == current_user.id,
            Project.is_active == True
        )
        
        # Filtrar por projeto
        if project_id:
            q = q.filter(Transcription.project_id == project_id)
        
        # Buscar por texto
        if query:
            q = q.filter(
                (Transcription.text.like(f'%{query}%')) |
                (Transcription.original_filename.like(f'%{query}%'))
            )
        
        results = q.order_by(Transcription.created_at.desc()).all()
        
        return jsonify([t.to_dict() for t in results]), 200
        
    except Exception as e:
        logger.error(f"Erro na busca: {str(e)}")
        return jsonify({"error": str(e)}), 500


@api_bp.route('/system/info', methods=['GET'])
@jwt_required_custom
def get_system_info(current_user):
    """Retorna informações do sistema"""
    try:
        info = transcriber.get_info()
        return jsonify(info), 200
    except Exception as e:
        logger.error(f"Erro ao obter info do sistema: {str(e)}")
        return jsonify({"error": str(e)}), 500
