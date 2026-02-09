"""
Consolidação de todas as rotas da aplicação
"""
# Importar blueprints
from app.routes_auth import auth_bp
from app.routes_projects import projects_bp
from app.routes_transcription import api_bp
from app.routes_web import web_bp

# Exportar para fácil importação
__all__ = ['auth_bp', 'projects_bp', 'api_bp', 'web_bp']

@web_bp.route('/')
def index():
    """Página principal"""
    return render_template('index.html')

@api_bp.route('/transcriptions', methods=['GET'])
def get_transcriptions():
    """Retorna todas as transcrições"""
    try:
        transcriptions = db.get_all_transcriptions()
        return jsonify(transcriptions)
    except Exception as e:
        logger.error(f"Erro ao obter transcrições: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/transcriptions/<filename>', methods=['GET'])
def get_transcription(filename):
    """Retorna uma transcrição específica"""
    try:
        transcription = db.get_transcription_by_filename(filename)
        if not transcription:
            return jsonify({"error": "Transcrição não encontrada"}), 404
        return jsonify(transcription)
    except Exception as e:
        logger.error(f"Erro ao obter transcrição: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/transcriptions/<filename>', methods=['DELETE'])
def delete_transcription(filename):
    """Deleta uma transcrição específica"""
    try:
        # Deleta do banco
        deleted = db.delete_transcription(filename)
        
        if not deleted:
            return jsonify({"error": "Transcrição não encontrada"}), 404
        
        # Opcionalmente, deleta o arquivo também
        delete_file = request.args.get('delete_file', 'false').lower() == 'true'
        if delete_file:
            file_path = AUDIO_DIR / filename
            if file_path.exists():
                os.remove(file_path)
        
        return jsonify({"message": "Transcrição deletada com sucesso"})
    except Exception as e:
        logger.error(f"Erro ao deletar transcrição: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/transcriptions', methods=['DELETE'])
def delete_all_transcriptions():
    """Deleta todas as transcrições"""
    try:
        delete_files = request.args.get('delete_files', 'false').lower() == 'true'
        
        if delete_files:
            # Deleta arquivos físicos
            for t in db.get_all_transcriptions():
                file_path = AUDIO_DIR / t['filename']
                if file_path.exists():
                    try:
                        os.remove(file_path)
                    except Exception as e:
                        logger.error(f"Erro ao deletar arquivo {t['filename']}: {str(e)}")
        
        count = db.delete_all_transcriptions()
        return jsonify({"message": f"{count} transcrições deletadas"})
    except Exception as e:
        logger.error(f"Erro ao deletar transcrições: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/search', methods=['POST'])
def search():
    """Busca transcrições com filtros avançados"""
    try:
        data = request.get_json() or {}
        
        query = data.get('query', '').strip()
        min_size = data.get('min_size')
        max_size = data.get('max_size')
        min_duration = data.get('min_duration')
        max_duration = data.get('max_duration')
        date_from = data.get('date_from')
        date_to = data.get('date_to')
        status = data.get('status')
        
        results = db.search_with_filters(
            query=query,
            min_size=min_size,
            max_size=max_size,
            min_duration=min_duration,
            max_duration=max_duration,
            date_from=date_from,
            date_to=date_to,
            status=status
        )
        return jsonify(results)
    except Exception as e:
        logger.error(f"Erro ao buscar: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/stats', methods=['GET'])
def get_stats():
    """Retorna estatísticas gerais"""
    try:
        stats = db.get_stats()
        return jsonify(stats)
    except Exception as e:
        logger.error(f"Erro ao obter estatísticas: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/frequent-terms', methods=['GET'])
def get_frequent_terms():
    """Retorna termos mais frequentes"""
    try:
        limit = request.args.get('limit', 20, type=int)
        terms = db.get_frequent_terms(limit)
        return jsonify([{"term": term, "count": count} for term, count in terms])
    except Exception as e:
        logger.error(f"Erro ao obter termos frequentes: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/audio/<filename>', methods=['GET'])
def serve_audio(filename):
    """Serve um arquivo de áudio para playback"""
    try:
        file_path = AUDIO_DIR / filename
        if not file_path.exists():
            return jsonify({"error": "Arquivo não encontrado"}), 404
        
        # Determinar MIME type
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if mime_type is None:
            # Fallback para formatos comuns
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
        
        return send_from_directory(AUDIO_DIR, filename, mimetype=mime_type)
    except Exception as e:
        logger.error(f"Erro ao servir áudio: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/retranscribe/<filename>', methods=['POST'])
def retranscribe(filename):
    """Re-transcreve um arquivo com configurações melhoradas"""
    try:
        transcription = db.get_transcription_by_filename(filename)
        if not transcription:
            return jsonify({"error": "Transcrição não encontrada"}), 404
        
        file_path = AUDIO_DIR / filename
        if not file_path.exists():
            return jsonify({"error": "Arquivo de áudio não encontrado"}), 404
        
        # Obter parâmetros opcionais
        data = request.get_json() or {}
        use_high_quality = data.get('high_quality', True)
        
        # Re-transcreve com mais cuidado
        logger.info(f"Re-transcrevendo: {filename} (high_quality={use_high_quality})")
        
        result = transcriber.transcribe(file_path, high_quality=use_high_quality)
        
        db.update_transcription(
            filename,
            result['text'],
            'completed',
            result.get('duration')
        )
        
        return jsonify({
            "message": "Re-transcrição concluída",
            "filename": filename,
            "text": result['text'],
            "duration": result.get('duration')
        })
    except Exception as e:
        logger.error(f"Erro na re-transcrição: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/upload', methods=['POST'])
def upload_file():
    """Faz upload e transcreve um arquivo de áudio"""
    try:
        if 'file' not in request.files:
            return jsonify({"error": "Nenhum arquivo enviado"}), 400
        
        file = request.files['file']
        
        if file.filename == '':
            return jsonify({"error": "Nome do arquivo vazio"}), 400
        
        # Verifica se o formato é suportado
        file_ext = Path(file.filename).suffix.lower()
        if file_ext not in SUPPORTED_FORMATS:
            return jsonify({
                "error": f"Formato não suportado. Suportados: {', '.join(SUPPORTED_FORMATS)}"
            }), 400
        
        # Salva o arquivo
        AUDIO_DIR.mkdir(exist_ok=True)
        filename = file.filename
        file_path = AUDIO_DIR / filename
        
        # Evita sobrescrever - adiciona número se necessário
        counter = 1
        original_filename = filename
        while file_path.exists():
            name_parts = Path(filename).stem
            ext = Path(filename).suffix
            filename = f"{name_parts}_{counter}{ext}"
            file_path = AUDIO_DIR / filename
            counter += 1
        
        file.save(str(file_path))
        file_size = os.path.getsize(file_path)
        
        # Adiciona ao banco com status 'processing'
        db.add_transcription(filename, original_filename, file_size)
        
        # Transcreve
        try:
            result = transcriber.transcribe(file_path)
            db.update_transcription(
                filename, 
                result['text'], 
                'completed',
                result.get('duration')
            )
            
            return jsonify({
                "message": "Arquivo transcrito com sucesso",
                "filename": filename,
                "text": result['text'],
                "duration": result.get('duration')
            }), 200
            
        except Exception as e:
            logger.error(f"Erro na transcrição: {str(e)}")
            db.update_transcription(filename, "", "error")
            return jsonify({"error": f"Erro na transcrição: {str(e)}"}), 500
    
    except Exception as e:
        logger.error(f"Erro no upload: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/refresh', methods=['POST'])
def refresh_directory():
    """Retorna a contagem de arquivos pendentes para processar"""
    try:
        if not AUDIO_DIR.exists():
            return jsonify({"error": "Diretório de áudios não existe"}), 400
        
        # Obtém lista de arquivos já no banco
        existing = {t['filename'] for t in db.get_all_transcriptions()}
        
        # Conta arquivos pendentes
        pending_files = []
        for file_path in AUDIO_DIR.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_FORMATS:
                if file_path.name not in existing:
                    pending_files.append(file_path.name)
        
        return jsonify({
            "pending_count": len(pending_files),
            "pending_files": pending_files[:20],  # Retorna primeiros 20 para preview
            "total_existing": len(existing),
            "total_in_folder": len(pending_files) + len(existing)
        }), 200
    
    except Exception as e:
        logger.error(f"Erro no refresh: {str(e)}")
        return jsonify({"error": str(e)}), 500

@api_bp.route('/refresh-stream', methods=['GET'])
def refresh_stream():
    """Processa arquivos e envia progresso via Server-Sent Events"""
    
    def generate():
        try:
            if not AUDIO_DIR.exists():
                yield f"data: {json.dumps({'type': 'error', 'message': 'Diretório não existe'})}\n\n"
                return
            
            # Obtém lista de arquivos já no banco
            existing = {t['filename'] for t in db.get_all_transcriptions()}
            
            # Lista arquivos pendentes
            pending_files = []
            for file_path in AUDIO_DIR.iterdir():
                if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_FORMATS:
                    if file_path.name not in existing:
                        pending_files.append(file_path)
            
            total = len(pending_files)
            
            if total == 0:
                yield f"data: {json.dumps({'type': 'complete', 'message': 'Nenhum arquivo novo encontrado', 'processed': 0, 'errors': 0, 'total': 0})}\n\n"
                return
            
            # Envia contagem inicial
            yield f"data: {json.dumps({'type': 'start', 'total': total})}\n\n"
            
            processed = 0
            errors = 0
            
            for i, file_path in enumerate(pending_files):
                filename = file_path.name
                current = i + 1
                
                # Envia status de início do arquivo
                yield f"data: {json.dumps({'type': 'processing', 'current': current, 'total': total, 'filename': filename})}\n\n"
                
                try:
                    file_size = file_path.stat().st_size
                    db.add_transcription(filename, filename, file_size)
                    
                    # Transcreve
                    result = transcriber.transcribe(file_path)
                    db.update_transcription(
                        filename,
                        result['text'],
                        'completed',
                        result.get('duration')
                    )
                    processed += 1
                    
                    # Envia sucesso
                    yield f"data: {json.dumps({'type': 'success', 'current': current, 'total': total, 'filename': filename, 'text_preview': result['text'][:100] if result['text'] else '', 'processed': processed, 'errors': errors})}\n\n"
                    
                except Exception as e:
                    logger.error(f"Erro ao processar {filename}: {str(e)}")
                    try:
                        db.update_transcription(filename, "", "error")
                    except:
                        pass
                    errors += 1
                    
                    # Envia erro
                    yield f"data: {json.dumps({'type': 'error_file', 'current': current, 'total': total, 'filename': filename, 'error': str(e), 'processed': processed, 'errors': errors})}\n\n"
            
            # Envia conclusão
            yield f"data: {json.dumps({'type': 'complete', 'message': 'Processamento concluído', 'processed': processed, 'errors': errors, 'total': total})}\n\n"
            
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

@api_bp.route('/directory', methods=['GET'])
def get_directory():
    """Retorna o diretório de áudios configurado"""
    return jsonify({
        "directory": str(AUDIO_DIR),
        "exists": AUDIO_DIR.exists()
    })
