"""
Rotas de transcrição de áudio
"""
from flask import Blueprint, request, jsonify, send_file, Response, stream_with_context, current_app
from pathlib import Path
from werkzeug.utils import secure_filename
from datetime import datetime
from urllib.parse import unquote
from concurrent.futures import ThreadPoolExecutor, as_completed
import queue
import threading
import os
import logging
import mimetypes
import json
from config import SUPPORTED_FORMATS, MAX_FILE_SIZE
from app.models import db, Project, Transcription
from app.auth import jwt_required_custom
from app.transcriber import get_transcriber, transcribe_file_worker, get_max_parallel_workers, is_model_ready
from app.routes_projects import get_relative_path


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

logger = logging.getLogger(__name__)

batch_jobs = {}
batch_jobs_lock = threading.Lock()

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


@api_bp.route('/transcriptions/<int:transcription_id>/export', methods=['GET'])
@jwt_required_custom
def export_transcription(current_user, transcription_id):
    """Exporta o texto da transcrição como arquivo .txt para download"""
    from io import BytesIO
    try:
        transcription = Transcription.query.join(Project).filter(
            Transcription.id == transcription_id,
            Project.user_id == current_user.id,
            Project.is_active == True
        ).first()

        if not transcription:
            return jsonify({"error": "Transcrição não encontrada"}), 404
        if not transcription.text:
            return jsonify({"error": "Transcrição sem texto"}), 404

        base_name = transcription.original_filename or transcription.filename or f"transcricao_{transcription_id}"
        txt_name = base_name.rsplit('.', 1)[0] + '.txt' if '.' in base_name else base_name + '.txt'

        buf = BytesIO(transcription.text.encode('utf-8'))
        buf.seek(0)
        return send_file(
            buf,
            mimetype='text/plain; charset=utf-8',
            as_attachment=True,
            download_name=txt_name,
        )
    except Exception as e:
        logger.error(f"Erro ao exportar transcrição {transcription_id}: {e}")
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


@api_bp.route('/audio/<int:project_id>/<path:filename>', methods=['GET'])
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
        
        # URL-decode o filename (para lidar com caracteres especiais e caminhos com subdirs)
        decoded_filename = unquote(filename)
        
        # Converter forward slashes em separador do SO (importante para Windows)
        normalized_filename = decoded_filename.replace('/', os.sep)
        
        # Coletar todos os diretórios a serem verificados
        directories_to_check = [project.audio_directory]
        if project.additional_directories:
            directories_to_check.extend(project.additional_directories)
        
        # Tentar encontrar o arquivo em qualquer um dos diretórios
        file_path = None
        found_in_dir = None
        
        for base_dir in directories_to_check:
            candidate_path = Path(base_dir) / normalized_filename
            
            # Validação de path traversal
            try:
                candidate_path.resolve().relative_to(Path(base_dir).resolve())
            except ValueError:
                # Arquivo está tentando sair do diretório, skip
                continue
            
            if candidate_path.exists():
                file_path = candidate_path
                found_in_dir = base_dir
                break
        
        if file_path is None:
            logger.error(f"Arquivo não encontrado: {decoded_filename}")
            logger.error(f"Diretórios verificados: {directories_to_check}")
            logger.error(f"Arquivo normalizado: {normalized_filename}")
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
        
        # Usar send_file com o caminho completo (funciona melhor com caminhos com subdiretórios)
        return send_file(
            str(file_path),
            mimetype=mime_type,
            as_attachment=False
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
        transcriber = get_transcriber()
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
        # No Windows, st_ctime é a data de criação. Usamos a menor entre mtime e ctime.
        stat = file_path.stat()
        file_mtime = stat.st_mtime
        file_ctime = getattr(stat, 'st_ctime', file_mtime)
        file_date = datetime.fromtimestamp(min(file_mtime, file_ctime))
        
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
            file_date=file_date,
            project_id=project.id
        )
        db.session.add(transcription)
        db.session.commit()
        
        # Transcrever
        try:
            transcriber = get_transcriber()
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
    def _emit_event(queue_ref, payload):
        try:
            queue_ref.put(payload, timeout=1)
        except queue.Full:
            try:
                queue_ref.get_nowait()
            except queue.Empty:
                pass
            queue_ref.put(payload, timeout=1)

    def _run_batch_job(app, queue_ref, stop_event, pending_files, valid_directories, project_id, user_id, job_key):
        with app.app_context():
            processed = 0
            errors = 0
            completed = 0
            submitted = 0
            total = len(pending_files)

            _emit_event(queue_ref, {"type": "start", "total": total})

            requested_workers = int(os.environ.get("WHISPER_PARALLEL_WORKERS", "1"))
            workers = get_max_parallel_workers(requested_workers)
            if workers < requested_workers:
                _emit_event(queue_ref, {
                    "type": "info",
                    "message": f"Workers reduzidos por VRAM: {workers}"
                })

            mode = os.environ.get("WHISPER_PARALLEL_MODE", "process").lower()
            if mode not in ["process", "hybrid"]:
                mode = "process"

            _emit_event(queue_ref, {
                "type": "info",
                "message": f"Modo: {mode} | Workers: {workers}"
            })

            # Avisa se o modelo precisa ser carregado ou baixado pela primeira vez
            if not is_model_ready():
                _emit_event(queue_ref, {
                    "type": "model_loading",
                    "message": "Carregando modelo de IA... Na primeira execução pode levar alguns minutos para baixar o modelo Whisper."
                })

            counts_lock = threading.Lock()

            def update_counts(is_error=False):
                nonlocal processed, errors, completed
                with counts_lock:
                    completed += 1
                    if is_error:
                        errors += 1
                    else:
                        processed += 1
                    return completed, processed, errors

            def update_submitted():
                nonlocal submitted
                with counts_lock:
                    submitted += 1
                    return submitted

            if workers <= 1:
                transcriber = get_transcriber()
                preload_queue = queue.Queue(maxsize=2)

                def preload_worker():
                    for file_path in pending_files:
                        if stop_event.is_set():
                            break
                        try:
                            audio = transcriber.load_audio(file_path)
                            preload_queue.put({
                                "file_path": file_path,
                                "audio": audio,
                                "error": None
                            })
                        except Exception as e:
                            preload_queue.put({
                                "file_path": file_path,
                                "audio": None,
                                "error": str(e)
                            })
                    preload_queue.put(None)

                threading.Thread(target=preload_worker, daemon=True).start()

                while True:
                    item = preload_queue.get()
                    if item is None:
                        break

                    file_path = item["file_path"]
                    audio = item["audio"]
                    preload_error = item["error"]

                    relative_path = get_relative_path(file_path, valid_directories)

                    submitted_count = update_submitted()
                    _emit_event(queue_ref, {
                        "type": "processing",
                        "current": submitted_count,
                        "total": total,
                        "filename": file_path.name,
                        "submitted": submitted_count,
                        "completed": completed
                    })

                    transcription = None
                    if stop_event.is_set():
                        break

                    try:
                        file_size = file_path.stat().st_size
                        # No Windows, st_ctime é a data de criação. Usamos a menor entre mtime e ctime.
                        stat = file_path.stat()
                        file_mtime = stat.st_mtime
                        file_ctime = getattr(stat, 'st_ctime', file_mtime)
                        file_date = datetime.fromtimestamp(min(file_mtime, file_ctime))

                        transcription = Transcription(
                            filename=relative_path,
                            original_filename=file_path.name,
                            status='processing',
                            file_size=file_size,
                            file_date=file_date,
                            project_id=project_id
                        )
                        db.session.add(transcription)
                        db.session.commit()

                        if preload_error:
                            raise RuntimeError(preload_error)

                        result = transcriber.transcribe(file_path, high_quality=False, audio=audio)

                        transcription.text = result['text']
                        transcription.status = 'completed'
                        transcription.duration = result.get('duration')
                        transcription.model_used = result.get('model_used')
                        db.session.commit()

                        current, processed, errors = update_counts(False)

                        _emit_event(queue_ref, {
                            "type": "success",
                            "current": current,
                            "total": total,
                            "filename": file_path.name,
                            "processed": processed,
                            "errors": errors,
                            "submitted": submitted,
                            "completed": current
                        })

                    except Exception as e:
                        logger.error(f"Erro ao processar {file_path.name}: {str(e)}")
                        if transcription:
                            transcription.status = 'error'
                            transcription.error_message = str(e)
                            db.session.commit()

                        current, processed, errors = update_counts(True)

                        _emit_event(queue_ref, {
                            "type": "error_file",
                            "current": current,
                            "total": total,
                            "filename": file_path.name,
                            "error": str(e),
                            "processed": processed,
                            "errors": errors,
                            "submitted": submitted,
                            "completed": current
                        })
            else:
                if mode == "hybrid":
                    pool_workers = max(1, workers - 1)
                    local_files = pending_files[:1]
                    pool_files = pending_files[1:]
                else:
                    pool_workers = workers
                    local_files = []
                    pool_files = pending_files

                executor = ThreadPoolExecutor(max_workers=pool_workers)
                with batch_jobs_lock:
                    job = batch_jobs.get(job_key)
                    if job is not None:
                        job["executor"] = executor
                futures = {}

                def local_worker(files):
                    if not files:
                        return
                    with app.app_context():
                        transcriber = get_transcriber()
                        for file_path in files:
                            if stop_event.is_set():
                                return
                            relative_path = get_relative_path(file_path, valid_directories)
                            submitted_count = update_submitted()
                            _emit_event(queue_ref, {
                                "type": "processing",
                                "current": submitted_count,
                                "total": total,
                                "filename": file_path.name,
                                "submitted": submitted_count,
                                "completed": completed
                            })

                            transcription = None
                            if stop_event.is_set():
                                return

                            try:
                                audio = transcriber.load_audio(file_path)
                                file_size = file_path.stat().st_size
                                # No Windows, st_ctime é a data de criação. Usamos a menor entre mtime e ctime.
                                stat = file_path.stat()
                                file_mtime = stat.st_mtime
                                file_ctime = getattr(stat, 'st_ctime', file_mtime)
                                file_date = datetime.fromtimestamp(min(file_mtime, file_ctime))

                                transcription = Transcription(
                                    filename=relative_path,
                                    original_filename=file_path.name,
                                    status='processing',
                                    file_size=file_size,
                                    file_date=file_date,
                                    project_id=project_id
                                )
                                db.session.add(transcription)
                                db.session.commit()

                                result = transcriber.transcribe(file_path, high_quality=False, audio=audio)

                                transcription.text = result['text']
                                transcription.status = 'completed'
                                transcription.duration = result.get('duration')
                                transcription.model_used = result.get('model_used')
                                db.session.commit()

                                current, processed, errors = update_counts(False)

                                _emit_event(queue_ref, {
                                    "type": "success",
                                    "current": current,
                                    "total": total,
                                    "filename": file_path.name,
                                    "processed": processed,
                                    "errors": errors,
                                    "submitted": submitted,
                                    "completed": current
                                })
                            except Exception as e:
                                logger.error(f"Erro ao processar {file_path.name}: {str(e)}")
                                if transcription:
                                    transcription.status = 'error'
                                    transcription.error_message = str(e)
                                    db.session.commit()

                                current, processed, errors = update_counts(True)

                                _emit_event(queue_ref, {
                                    "type": "error_file",
                                    "current": current,
                                    "total": total,
                                    "filename": file_path.name,
                                    "error": str(e),
                                    "processed": processed,
                                    "errors": errors,
                                    "submitted": submitted,
                                    "completed": current
                                })

                local_thread = threading.Thread(target=local_worker, args=(local_files,), daemon=True)
                local_thread.start()

                try:
                    for file_path in pool_files:
                        if stop_event.is_set():
                            break
                        relative_path = get_relative_path(file_path, valid_directories)
                        file_size = file_path.stat().st_size
                        # No Windows, st_ctime é a data de criação. Usamos a menor entre mtime e ctime.
                        stat = file_path.stat()
                        file_mtime = stat.st_mtime
                        file_ctime = getattr(stat, 'st_ctime', file_mtime)
                        file_date = datetime.fromtimestamp(min(file_mtime, file_ctime))

                        transcription = Transcription(
                            filename=relative_path,
                            original_filename=file_path.name,
                            status='processing',
                            file_size=file_size,
                            file_date=file_date,
                            project_id=project_id
                        )
                        db.session.add(transcription)
                        db.session.commit()

                        future = executor.submit(transcribe_file_worker, str(file_path), False)
                        futures[future] = {
                            "transcription_id": transcription.id,
                            "file_path": file_path
                        }

                        submitted_count = update_submitted()
                        _emit_event(queue_ref, {
                            "type": "processing",
                            "current": submitted_count,
                            "total": total,
                            "filename": file_path.name,
                            "submitted": submitted_count,
                            "completed": completed
                        })

                    for future in as_completed(futures):
                        if stop_event.is_set():
                            break
                        meta = futures[future]
                        file_path = meta["file_path"]
                        transcription = Transcription.query.get(meta["transcription_id"])

                        try:
                            result = future.result()
                            if transcription:
                                transcription.text = result['text']
                                transcription.status = 'completed'
                                transcription.duration = result.get('duration')
                                transcription.model_used = result.get('model_used')
                                db.session.commit()

                            current, processed, errors = update_counts(False)

                            _emit_event(queue_ref, {
                                "type": "success",
                                "current": current,
                                "total": total,
                                "filename": file_path.name,
                                "processed": processed,
                                "errors": errors,
                                "submitted": submitted,
                                "completed": current
                            })

                        except Exception as e:
                            logger.error(f"Erro ao processar {file_path.name}: {str(e)}")
                            if transcription:
                                transcription.status = 'error'
                                transcription.error_message = str(e)
                                db.session.commit()

                            current, processed, errors = update_counts(True)

                            _emit_event(queue_ref, {
                                "type": "error_file",
                                "current": current,
                                "total": total,
                                "filename": file_path.name,
                                "error": str(e),
                                "processed": processed,
                                "errors": errors,
                                "submitted": submitted,
                                "completed": current
                            })
                finally:
                    if stop_event.is_set():
                        executor.shutdown(wait=False, cancel_futures=True)
                    else:
                        executor.shutdown(wait=True, cancel_futures=False)
                    local_thread.join(timeout=2)
                    with batch_jobs_lock:
                        job = batch_jobs.get(job_key)
                        if job is not None:
                            job.pop("executor", None)

            if stop_event.is_set():
                _emit_event(queue_ref, {
                    "type": "stopped",
                    "processed": processed,
                    "errors": errors,
                    "total": total
                })
            _emit_event(queue_ref, {
                "type": "complete",
                "processed": processed,
                "errors": errors,
                "total": total
            })
            _emit_event(queue_ref, None)

    def generate():
        try:
            project = Project.query.filter_by(
                id=project_id,
                user_id=current_user.id,
                is_active=True
            ).first()

            if not project:
                yield f"data: {json.dumps({'type': 'error', 'message': 'Projeto não encontrado'})}\n\n"
                return

            directories_to_scan = [project.audio_directory]
            if project.additional_directories:
                directories_to_scan.extend(project.additional_directories)

            valid_directories = []
            for dir_path in directories_to_scan:
                audio_dir = Path(dir_path)
                if audio_dir.exists():
                    valid_directories.append(dir_path)

            if not valid_directories:
                yield f"data: {json.dumps({'type': 'error', 'message': 'Nenhum diretório válido'})}\n\n"
                return

            existing = {t.filename for t in project.transcriptions}
            all_audio_files = get_all_audio_files_recursive(valid_directories)

            pending_files = []
            for file_path in all_audio_files:
                relative_path = get_relative_path(file_path, valid_directories)
                if relative_path not in existing:
                    pending_files.append(file_path)

            total = len(pending_files)
            if total == 0:
                yield f"data: {json.dumps({'type': 'complete', 'message': 'Nenhum arquivo novo'})}\n\n"
                return

            app = current_app._get_current_object()
            job_key = f"{current_user.id}:{project_id}"

            with batch_jobs_lock:
                job = batch_jobs.get(job_key)
                if job and job.get("thread") and job["thread"].is_alive():
                    queue_ref = job["queue"]
                else:
                    queue_ref = queue.Queue(maxsize=200)
                    stop_event = threading.Event()
                    job = {
                        "queue": queue_ref,
                        "thread": None,
                        "stop_event": stop_event
                    }
                    batch_jobs[job_key] = job
                    thread = threading.Thread(
                        target=_run_batch_job,
                        args=(app, queue_ref, stop_event, pending_files, valid_directories, project_id, current_user.id, job_key),
                        daemon=True
                    )
                    job["thread"] = thread
                    thread.start()

            while True:
                event = queue_ref.get()
                if event is None:
                    break
                yield f"data: {json.dumps(event)}\n\n"
                if event.get("type") == "complete":
                    break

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


@api_bp.route('/projects/<int:project_id>/batch-transcribe/stop', methods=['POST'])
@jwt_required_custom
def stop_batch_transcribe(current_user, project_id):
    """Solicita parada do processamento em lote"""
    job_key = f"{current_user.id}:{project_id}"
    with batch_jobs_lock:
        job = batch_jobs.get(job_key)
        if not job:
            return jsonify({"message": "Nenhum processamento em andamento"}), 200

        stop_event = job.get("stop_event")
        if stop_event:
            stop_event.set()
        executor = job.get("executor")
        if executor:
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
            try:
                processes = getattr(executor, "_processes", {})
                for proc in processes.values():
                    try:
                        proc.terminate()
                    except Exception:
                        pass
            except Exception:
                pass
        queue_ref = job.get("queue")
        if queue_ref:
            try:
                queue_ref.put({"type": "stopped", "message": "Interrompido pelo usuario"}, timeout=1)
            except Exception:
                pass

    return jsonify({"message": "Parada solicitada"}), 200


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
        
        results = q.order_by(
            Transcription.file_date.desc().nullslast(),
            Transcription.created_at.desc()
        ).all()
        
        return jsonify([t.to_dict() for t in results]), 200
        
    except Exception as e:
        logger.error(f"Erro na busca: {str(e)}")
        return jsonify({"error": str(e)}), 500


@api_bp.route('/system/info', methods=['GET'])
@jwt_required_custom
def get_system_info(current_user):
    """Retorna informações do sistema"""
    try:
        transcriber = get_transcriber()
        info = transcriber.get_info()
        return jsonify(info), 200
    except Exception as e:
        logger.error(f"Erro ao obter info do sistema: {str(e)}")
        return jsonify({"error": str(e)}), 500
