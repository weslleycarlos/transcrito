import whisper
import os
import torch
from pathlib import Path
from config import WHISPER_MODEL_FAST, WHISPER_MODEL_QUALITY, FFMPEG_PATH, WHISPER_DEVICE
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configurar ffmpeg se o caminho existir
if FFMPEG_PATH and os.path.exists(FFMPEG_PATH):
    os.environ["PATH"] = os.path.dirname(FFMPEG_PATH) + os.pathsep + os.environ.get("PATH", "")
    logger.info(f"FFmpeg configurado: {FFMPEG_PATH}")
elif FFMPEG_PATH:
    logger.warning(f"FFmpeg não encontrado em: {FFMPEG_PATH}")


class AudioTranscriber:
    def __init__(self):
        """Inicializa o transcriber com detecção automática de hardware"""
        self.device = self._detect_device()
        logger.info(f"Dispositivo selecionado: {self.device}")
        
        # Modelos serão carregados sob demanda
        self.model_fast = None
        self.model_quality = None
        self.model_fast_name = WHISPER_MODEL_FAST
        self.model_quality_name = WHISPER_MODEL_QUALITY
        
        # Cache de informações
        self._gpu_info_logged = False
    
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
                self.model_quality = whisper.load_model(self.model_quality_name, device=self.device)
                logger.info(f"Modelo {self.model_quality_name} carregado com sucesso")
                self._log_gpu_info()
            return self.model_quality, self.model_quality_name
        else:
            if self.model_fast is None:
                logger.info(f"Carregando modelo rápido: {self.model_fast_name} no {self.device}")
                self.model_fast = whisper.load_model(self.model_fast_name, device=self.device)
                logger.info(f"Modelo {self.model_fast_name} carregado com sucesso")
                self._log_gpu_info()
            return self.model_fast, self.model_fast_name

    def transcribe(self, file_path, high_quality=False):
        """
        Transcreve um arquivo de áudio com otimização de hardware
        
        Args:
            file_path: Caminho do arquivo de áudio
            high_quality: Se True, usa modelo de qualidade (mais lento, mais preciso)
            
        Returns:
            dict com 'text', 'duration', 'language' e 'model_used'
        """
        try:
            # Verifica se o arquivo existe
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")
            
            # Seleciona modelo
            model, model_name = self._get_model(high_quality)
            
            logger.info(f"Transcrevendo: {file_path} (modelo={model_name}, device={self.device})")
            
            # Configurações de transcrição otimizadas
            transcribe_options = {
                "language": "pt",
                "task": "transcribe",
                "fp16": self.device == "cuda",  # Usa FP16 apenas em GPU para melhor performance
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
                    "beam_size": 1,  # Mais rápido
                    "best_of": 1,
                    "temperature": 0,
                })
            
            # Transcrição
            result = model.transcribe(str(file_path), **transcribe_options)
            
            text = result.get("text", "").strip()
            duration = result.get("duration", 0)
            language = result.get("language", "unknown")
            
            logger.info(f"Transcrição concluída: {file_path} ({duration:.1f}s)")
            
            return {
                "text": text,
                "duration": duration,
                "language": language,
                "model_used": model_name,
                "device_used": self.device
            }
            
        except FileNotFoundError as e:
            logger.error(f"Arquivo não encontrado: {file_path}")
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


# Instância global
transcriber = AudioTranscriber()
