import whisper
import whisper.audio
import os
import torch
import subprocess
import threading
import numpy as np
from pathlib import Path
import config as _config
from config import FFMPEG_PATH, WHISPER_DEVICE, MODELS_DIR
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configurar ffmpeg se o caminho existir
if FFMPEG_PATH and os.path.exists(FFMPEG_PATH):
    ffmpeg_dir = os.path.dirname(FFMPEG_PATH)
    if ffmpeg_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")
    logger.info(f"FFmpeg configurado: {FFMPEG_PATH}")

    # Monkey-patch whisper.audio.load_audio para usar caminho absoluto do ffmpeg
    # O whisper hardcoda "ffmpeg" como comando, que falha em executaveis frozen no Windows
    _FFMPEG_BIN = FFMPEG_PATH
    _SAMPLE_RATE = whisper.audio.SAMPLE_RATE

    def _patched_load_audio(file: str, sr: int = _SAMPLE_RATE):
        cmd = [
            _FFMPEG_BIN,
            "-nostdin",
            "-threads", "0",
            "-i", file,
            "-f", "s16le",
            "-ac", "1",
            "-acodec", "pcm_s16le",
            "-ar", str(sr),
            "-"
        ]
        try:
            out = subprocess.run(cmd, capture_output=True, check=True).stdout
        except subprocess.CalledProcessError as e:
            raise RuntimeError(
                f"Falha ao carregar audio: {e.stderr.decode(errors='replace')}"
            ) from e
        return np.frombuffer(out, np.int16).flatten().astype(np.float32) / 32768.0

    whisper.audio.load_audio = _patched_load_audio
    whisper.load_audio = _patched_load_audio
    logger.info(f"Whisper monkey-patched para usar ffmpeg em: {_FFMPEG_BIN}")

elif FFMPEG_PATH:
    logger.warning(f"FFmpeg nao encontrado em: {FFMPEG_PATH}")
else:
    logger.warning("FFmpeg nao detectado. A transcricao de audio pode falhar.")


class AudioTranscriber:
    def __init__(self):
        """Inicializa o transcriber com detecção automática de hardware"""
        self.device = self._detect_device()
        logger.info(f"Dispositivo selecionado: {self.device}")

        # Ajustes de performance
        torch_threads = int(os.environ.get("TORCH_NUM_THREADS", "4"))
        try:
            torch.set_num_threads(torch_threads)
            logger.info(f"Torch threads: {torch_threads}")
        except Exception as e:
            logger.warning(f"Nao foi possivel configurar torch threads: {e}")

        if self.device == "cuda":
            try:
                import sys
                if getattr(sys, 'frozen', False):
                    # No build portátil, o cudnn_engines_precompiled DLL é removido para
                    # reduzir tamanho. Desabilitar cuDNN força PyTorch a usar kernels CUDA
                    # nativos, que funcionam sem esse DLL e têm desempenho similar para
                    # o modelo small.
                    torch.backends.cudnn.enabled = False
                    logger.info("cuDNN desabilitado (modo portátil) - usando kernels CUDA nativos")
                else:
                    torch.backends.cudnn.benchmark = True
                    logger.info("cuDNN benchmark habilitado")
            except Exception as e:
                logger.warning(f"Nao foi possivel configurar cuDNN: {e}")
        
        # Modelos serão carregados sob demanda
        self.model_fast = None
        self.model_quality = None
        # Lê do módulo config diretamente (não da cópia importada no topo do módulo),
        # para pegar o valor atualizado pelo save_config antes da criação do singleton.
        self.model_fast_name = _config.WHISPER_MODEL_FAST
        self.model_quality_name = _config.WHISPER_MODEL_QUALITY
        
        # Lock para serializar inferência GPU (kv_cache não é thread-safe)
        self._inference_lock = threading.Lock()
        
        # Cache de informações
        self._gpu_info_logged = False

        # Warmup opcional do modelo rapido
        warmup_enabled = os.environ.get("WHISPER_WARMUP", "true").lower() == "true"
        if warmup_enabled:
            try:
                self._get_model(high_quality=False)
                logger.info("Warmup do modelo rapido concluido")
            except Exception as e:
                logger.warning(f"Warmup do modelo rapido falhou: {e}")
    
    def _detect_device(self):
        """Detecta o melhor dispositivo disponível (CUDA > CPU)"""
        if WHISPER_DEVICE.lower() == 'cpu':
            return 'cpu'
        elif WHISPER_DEVICE.lower() == 'cuda':
            if torch.cuda.is_available():
                return 'cuda'
            else:
                logger.warning("CUDA solicitado mas não disponível. Usando CPU.")
                return 'cpu'
        else:  # auto
            if torch.cuda.is_available():
                return 'cuda'
            return 'cpu'
    
    def _log_gpu_info(self):
        """Loga informações da GPU uma única vez"""
        if self._gpu_info_logged or self.device == 'cpu':
            return
        
        try:
            if torch.cuda.is_available():
                gpu_name = torch.cuda.get_device_name(0)
                gpu_memory = torch.cuda.get_device_properties(0).total_memory / 1024**3
                logger.info(f"GPU detectada: {gpu_name} ({gpu_memory:.1f} GB)")
                logger.info(f"CUDA version: {torch.version.cuda}")
            self._gpu_info_logged = True
        except Exception as e:
            logger.error(f"Erro ao obter informações da GPU: {e}")
    
    def _get_model(self, high_quality=False):
        """Carrega o modelo apropriado (com lazy loading)"""
        if high_quality:
            if self.model_quality is None:
                logger.info(f"Carregando modelo de qualidade: {self.model_quality_name} no {self.device}")
                self.model_quality = whisper.load_model(
                    self.model_quality_name, device=self.device,
                    download_root=str(MODELS_DIR / 'whisper')
                )
                logger.info(f"Modelo {self.model_quality_name} carregado com sucesso")
                self._log_gpu_info()
            return self.model_quality, self.model_quality_name
        else:
            if self.model_fast is None:
                logger.info(f"Carregando modelo rápido: {self.model_fast_name} no {self.device}")
                self.model_fast = whisper.load_model(
                    self.model_fast_name, device=self.device,
                    download_root=str(MODELS_DIR / 'whisper')
                )
                logger.info(f"Modelo {self.model_fast_name} carregado com sucesso")
                self._log_gpu_info()
            return self.model_fast, self.model_fast_name

    def transcribe(self, file_path, high_quality=False, audio=None):
        """
        Transcreve um arquivo de áudio com otimização de hardware
        
        Args:
            file_path: Caminho do arquivo de áudio
            high_quality: Se True, usa modelo de qualidade (mais lento, mais preciso)
            audio: Audio ja decodificado (numpy array), opcional
            
        Returns:
            dict com 'text', 'duration', 'language' e 'model_used'
        """
        try:
            # Verifica se o arquivo existe (quando audio nao foi pre-carregado)
            if audio is None and not os.path.exists(file_path):
                raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")
            
            # Seleciona modelo
            model, model_name = self._get_model(high_quality)
            
            logger.info(f"Transcrevendo: {file_path} (modelo={model_name}, device={self.device})")
            
            # Configurações de transcrição otimizadas para pt-BR
            transcribe_options = {
                "language": "pt",
                "task": "transcribe",
                "fp16": self.device == "cuda",
                "verbose": False,
            }
            
            if high_quality:
                # Configurações para maior acurácia
                transcribe_options.update({
                    "beam_size": 5,
                    "best_of": 5,
                    "temperature": 0,
                    "condition_on_previous_text": True,
                    "compression_ratio_threshold": 2.4,
                    "logprob_threshold": -1.0,
                    "no_speech_threshold": 0.6,
                })
            else:
                # Configurações para velocidade
                transcribe_options.update({
                    "beam_size": 1,
                    "best_of": 1,
                    "temperature": 0,
                })
            
            # Serializar inferência GPU — kv_cache do whisper não é thread-safe
            with self._inference_lock:
                if audio is not None:
                    result = model.transcribe(audio, **transcribe_options)
                else:
                    result = model.transcribe(str(file_path), **transcribe_options)
            
            text = result.get("text", "").strip()
            duration = result.get("duration", 0)
            language = result.get("language", "unknown")

            if not duration or duration <= 0:
                try:
                    if audio is None:
                        audio = whisper.load_audio(str(file_path))
                    duration = len(audio) / 16000.0
                except Exception:
                    duration = 0
            
            logger.info(f"Transcrição concluída: {file_path} ({duration:.1f}s)")
            
            return {
                "text": text,
                "duration": duration,
                "language": language,
                "model_used": model_name,
                "device_used": self.device
            }
            
        except FileNotFoundError as e:
            error_str = str(e)
            # Diferenciar entre arquivo de audio nao encontrado e ffmpeg nao encontrado
            if "ffmpeg" in error_str.lower() or "WinError" in error_str:
                logger.error(f"FFmpeg nao encontrado ao transcrever {file_path}. Verifique se ffmpeg.exe esta acessivel.")
                raise RuntimeError(
                    f"FFmpeg nao encontrado. Coloque ffmpeg.exe na pasta do aplicativo ou instale no sistema. "
                    f"Erro original: {error_str}"
                )
            else:
                logger.error(f"Arquivo nao encontrado: {file_path}")
                raise
        
        except torch.cuda.OutOfMemoryError as e:
            logger.error(f"Erro de memória GPU ao transcrever {file_path}")
            logger.error("Tente usar um modelo menor ou processar em CPU")
            raise RuntimeError(
                f"Memória GPU insuficiente para modelo {model_name}. "
                f"Sugestões: 1) Use modelo menor, 2) Configure WHISPER_DEVICE=cpu"
            )
        
        except Exception as e:
            import traceback
            error_msg = str(e)
            logger.error(f"Erro detalhado ao transcrever {file_path}:")
            logger.error(f"Tipo: {type(e).__name__}")
            logger.error(f"Mensagem: {error_msg}")
            logger.error(f"Traceback:\n{traceback.format_exc()}")
            
            if "ffmpeg" in error_msg.lower() or "WinError 2" in error_msg:
                logger.error("FFMPEG não encontrado! Instale o ffmpeg:")
                logger.error("Windows: choco install ffmpeg OU baixe em https://ffmpeg.org/download.html")
                logger.error("Adicione o ffmpeg ao PATH do sistema")
                raise RuntimeError(
                    "FFmpeg não está instalado ou não foi encontrado no PATH. "
                    "Instale o ffmpeg e configure a variável FFMPEG_PATH ou adicione ao PATH do sistema."
                )
            raise

    def load_audio(self, file_path):
        """Decodifica audio com ffmpeg para pre-carregar em CPU"""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

        return whisper.load_audio(str(file_path))
    
    def unload_models(self):
        """Descarrega modelos da memória (útil para liberar RAM/VRAM)"""
        if self.model_fast is not None:
            del self.model_fast
            self.model_fast = None
            logger.info("Modelo rápido descarregado")
        
        if self.model_quality is not None:
            del self.model_quality
            self.model_quality = None
            logger.info("Modelo de qualidade descarregado")
        
        if self.device == "cuda":
            torch.cuda.empty_cache()
            logger.info("Cache CUDA limpo")
    
    def get_info(self):
        """Retorna informações sobre o transcriber"""
        info = {
            "device": self.device,
            "model_fast": self.model_fast_name,
            "model_quality": self.model_quality_name,
            "model_fast_loaded": self.model_fast is not None,
            "model_quality_loaded": self.model_quality is not None,
        }
        
        if self.device == "cuda" and torch.cuda.is_available():
            info["gpu_name"] = torch.cuda.get_device_name(0)
            info["gpu_memory_total"] = f"{torch.cuda.get_device_properties(0).total_memory / 1024**3:.1f} GB"
            if torch.cuda.memory_allocated() > 0:
                info["gpu_memory_used"] = f"{torch.cuda.memory_allocated() / 1024**3:.1f} GB"
        
        return info


# Singleton lazy thread-safe (evita carregar modelos no import)
_transcriber_instance = None
_transcriber_lock = threading.Lock()


def get_transcriber():
    global _transcriber_instance
    if _transcriber_instance is None:
        with _transcriber_lock:
            # Double-check locking
            if _transcriber_instance is None:
                _transcriber_instance = AudioTranscriber()
    return _transcriber_instance


def transcribe_file_worker(file_path, high_quality=False):
    """Worker para transcricao em processo separado (ProcessPoolExecutor).
    
    Este worker roda em um processo NOVO no Windows, entao precisamos
    garantir que o ffmpeg esta no PATH novamente.
    """
    # Re-configurar ffmpeg no processo filho
    from config import FFMPEG_PATH as _ffp
    if _ffp and os.path.exists(_ffp):
        ffmpeg_dir = os.path.dirname(_ffp)
        if ffmpeg_dir not in os.environ.get("PATH", ""):
            os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")

    transcriber = get_transcriber()
    return transcriber.transcribe(file_path, high_quality=high_quality)


def get_max_parallel_workers(requested):
    """Limita workers pelo VRAM disponivel (quando CUDA esta ativo)"""
    try:
        requested = int(requested)
    except Exception:
        requested = 1

    if requested <= 1:
        return 1

    if not torch.cuda.is_available():
        return 1

    try:
        per_worker_gb = float(os.environ.get("WHISPER_GPU_WORKER_VRAM_GB", "3.0"))
    except Exception:
        per_worker_gb = 3.0

    try:
        total_gb = torch.cuda.get_device_properties(0).total_memory / 1024**3
        max_by_mem = max(1, int(total_gb // per_worker_gb))
        return min(requested, max_by_mem)
    except Exception:
        return min(requested, 2)


def is_model_ready():
    """Retorna True se o modelo rápido já está carregado em memória."""
    return (_transcriber_instance is not None and
            _transcriber_instance.model_fast is not None)
