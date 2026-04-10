import os
import sys
import shutil
from pathlib import Path
from dotenv import load_dotenv
from hardware_optimizer import HardwareOptimizer

# Carregar variáveis de ambiente
load_dotenv()

# Diretório base do projeto
BASE_DIR = Path(__file__).resolve().parent

# Ambiente
ENV = os.environ.get('ENV', 'development')
IS_PRODUCTION = ENV == 'production'

# PyInstaller support
IS_FROZEN = getattr(sys, 'frozen', False)
BUNDLE_DIR = Path(getattr(sys, '_MEIPASS', BASE_DIR))
EXE_DIR = Path(sys.executable).parent if IS_FROZEN else BASE_DIR

# Configurações Flask
DEBUG = os.environ.get('DEBUG', 'True').lower() == 'true' and not IS_PRODUCTION
HOST = os.environ.get('HOST', '127.0.0.1')
PORT = int(os.environ.get('PORT', 8000))

# Segurança
SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'dev-jwt-secret-key-change-in-production')
JWT_ACCESS_TOKEN_EXPIRES = 24 * 60 * 60  # 24 horas

# Database - SQLite (dev) ou PostgreSQL (prod)
DATABASE_URL = os.environ.get('DATABASE_URL', '')
if not DATABASE_URL:
    # SQLite para desenvolvimento - Se estiver no EXE, usa a pasta do EXE
    db_path = EXE_DIR / "transcriptions.db"
    SQLALCHEMY_DATABASE_URI = f'sqlite:///{db_path}'
else:
    # PostgreSQL para produção
    SQLALCHEMY_DATABASE_URI = DATABASE_URL

SQLALCHEMY_TRACK_MODIFICATIONS = False
SQLALCHEMY_ENGINE_OPTIONS = {
    'pool_pre_ping': True,
    'pool_recycle': 300,
}

# Diretório de áudios (legado - agora cada projeto tem seu próprio diretório)
AUDIO_DIR = BASE_DIR / "audios"
AUDIO_DIR.mkdir(exist_ok=True)

# Whisper - Auto-otimização
rec = HardwareOptimizer.recommend_settings()

# tiny = mais rápido | base = rápido | small = equilibrado | medium = qualidade | large = melhor qualidade
WHISPER_MODEL_FAST = os.environ.get('WHISPER_MODEL_FAST', 'base')
WHISPER_MODEL_QUALITY = os.environ.get('WHISPER_MODEL_QUALITY', rec['quality_model'])
WHISPER_DEVICE = os.environ.get('WHISPER_DEVICE', rec['device'])

# Override com configuração salva pelo usuário (persiste entre reinicializações)
_config_json = EXE_DIR / "transcrito_config.json"
if _config_json.exists():
    try:
        import json as _json
        _saved_cfg = _json.loads(_config_json.read_text(encoding='utf-8'))
        if _saved_cfg.get('model_fast'):
            WHISPER_MODEL_FAST = _saved_cfg['model_fast']
        if _saved_cfg.get('model_quality'):
            WHISPER_MODEL_QUALITY = _saved_cfg['model_quality']
    except Exception:
        pass
SUPPORTED_FORMATS = [".opus", ".mp4a", ".mpga", ".mp3", ".wav", ".m4a", ".ogg", ".webm", ".aac", ".flac", ".wma", ".mp4", ".mkv", ".avi", ".mov"]

# Pasta para modelos (dentro do EXE_DIR para persistencia)
MODELS_DIR = EXE_DIR / "models"
MODELS_DIR.mkdir(exist_ok=True)
# Configurar cache para que o whisper baixe modelos na pasta correta
os.environ["XDG_CACHE_HOME"] = str(MODELS_DIR)

# FFmpeg - Auto-detect ou caminho personalizado
FFMPEG_PATH = os.environ.get('FFMPEG_PATH', '')
if not FFMPEG_PATH:
    # Tentar detectar automaticamente (ordem de prioridade)
    _ffmpeg_candidates = [
        BUNDLE_DIR / "ffmpeg.exe",        # PyInstaller _internal (binaries vao pra ca)
        EXE_DIR / "ffmpeg.exe",           # Ao lado do .exe
        EXE_DIR / "ffmpeg" / "bin" / "ffmpeg.exe",
        Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
    ]
    detected = shutil.which('ffmpeg')
    if detected:
        FFMPEG_PATH = detected
    else:
        for candidate in _ffmpeg_candidates:
            if candidate.exists():
                FFMPEG_PATH = str(candidate)
                break

# Upload
MAX_FILE_SIZE_MB = int(os.environ.get('MAX_FILE_SIZE_MB', 500))
MAX_FILE_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024

# CORS
CORS_ORIGINS = ['http://localhost:8000', 'http://127.0.0.1:8000']
if IS_PRODUCTION:
    # Adicionar origens de produção se necessário
    CORS_ORIGINS = os.environ.get('CORS_ORIGINS', '').split(',') if os.environ.get('CORS_ORIGINS') else []

# Stopwords para análise de termos frequentes (palavras a ignorar)
STOPWORDS = {"a", "o", "e", "de", "da", "do", "que", "em", "para", "com", "um", "uma", 
             "os", "as", "no", "na", "por", "se", "não", "mais", "mas", "como", "eu",
             "ele", "ela", "você", "isso", "esse", "essa", "este", "esta", "aqui",
             "ali", "lá", "já", "vai", "bem", "só", "também", "muito", "então",
             "porque", "quando", "onde", "ser", "ter", "fazer", "ir", "vir", "estar",
             "é", "são", "foi", "foram", "era", "eram", "tinha", "tem", "ao", "aos",
             "à", "às", "num", "numa", "nos", "nas", "pelo", "pela", "pelos", "pelas"}
