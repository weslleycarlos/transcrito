import os
import shutil
from pathlib import Path
from dotenv import load_dotenv

# Carregar variáveis de ambiente
load_dotenv()

# Diretório base do projeto
BASE_DIR = Path(__file__).resolve().parent

# Ambiente
ENV = os.environ.get('ENV', 'development')
IS_PRODUCTION = ENV == 'production'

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
    # SQLite para desenvolvimento
    SQLALCHEMY_DATABASE_URI = f'sqlite:///{BASE_DIR / "transcriptions.db"}'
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

# Whisper - Modelos (upgraded)
# tiny = mais rápido | base = rápido | small = equilibrado | medium = qualidade | large = melhor qualidade
WHISPER_MODEL_FAST = os.environ.get('WHISPER_MODEL_FAST', 'small')  # Upgraded: tiny -> small
WHISPER_MODEL_QUALITY = os.environ.get('WHISPER_MODEL_QUALITY', 'medium')  # Upgraded: small -> medium
WHISPER_DEVICE = os.environ.get('WHISPER_DEVICE', 'auto')  # auto, cpu, cuda
SUPPORTED_FORMATS = [".opus", ".mp4a", ".mpga", ".mp3", ".wav", ".m4a", ".ogg", ".webm"]

# FFmpeg - Auto-detect ou caminho personalizado
FFMPEG_PATH = os.environ.get('FFMPEG_PATH', '')
if not FFMPEG_PATH:
    # Tentar detectar automaticamente
    detected = shutil.which('ffmpeg')
    if detected:
        FFMPEG_PATH = detected
    elif os.path.exists(r"C:\ffmpeg\bin\ffmpeg.exe"):
        FFMPEG_PATH = r"C:\ffmpeg\bin\ffmpeg.exe"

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
