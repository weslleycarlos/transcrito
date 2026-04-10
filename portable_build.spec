# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for Transcrito - Desktop Audio Transcription App
Build command: pyinstaller --clean --workpath build --distpath dist portable_build.spec
"""

import os
import sys
import re
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

# ── Paths ──────────────────────────────────────────────────────────────────
PROJECT_DIR = os.path.abspath(SPECPATH)
VENV_SITE = os.path.join(PROJECT_DIR, 'venv', 'Lib', 'site-packages')

# ── Data files to bundle ───────────────────────────────────────────────────
datas = [
    # App templates and static assets
    (os.path.join(PROJECT_DIR, 'templates'), 'templates'),
    (os.path.join(PROJECT_DIR, 'static'), 'static'),
    # Logo
    (os.path.join(PROJECT_DIR, 'transcrito.png'), '.'),
    # Whisper assets (tokenizer files, mel filters)
    (os.path.join(VENV_SITE, 'whisper', 'assets'), os.path.join('whisper', 'assets')),
]

# Collect additional data files from packages that need them
datas += collect_data_files('whisper')
datas += collect_data_files('webview')

# Remove modelo .pt que pode ter sido incluido via collect_data_files
# O modelo sera baixado na primeira execucao pelo usuario
datas = [(src, dst) for src, dst in datas if not src.endswith('.pt')]

# ── Hidden imports ─────────────────────────────────────────────────────────
hiddenimports = [
    # Flask and extensions
    'flask',
    'flask_cors',
    'flask_jwt_extended',
    'flask_bcrypt',
    'flask_sqlalchemy',
    'sqlalchemy',
    'sqlalchemy.dialects.sqlite',
    'sqlalchemy.dialects.postgresql',
    # Whisper / ML
    'whisper',
    'torch',
    'torch.nn',
    'torch.nn.functional',
    'tqdm',
    'numpy',
    'tiktoken',
    'tiktoken_ext',
    'tiktoken_ext.openai_public',
    # Audio
    'pydub',
    # Web / UI
    'webview',
    'webview.platforms.edgechromium',
    # Utilities
    'dotenv',
    'bcrypt',
    'werkzeug',
    'werkzeug.serving',
    'waitress',
    'jinja2',
    'markupsafe',
    'click',
    'itsdangerous',
    'psycopg2',
    # App modules
    'app',
    'app.models',
    'app.auth',
    'app.routes',
    'app.routes_auth',
    'app.routes_projects',
    'app.routes_transcription',
    'app.routes_utils',
    'app.routes_web',
    'app.transcriber',
    'config',
    'hardware_optimizer',
]

# Collect torch submodules (necessary for CUDA inference)
hiddenimports += collect_submodules('torch')
hiddenimports += collect_submodules('whisper')
hiddenimports += collect_submodules('tiktoken')
hiddenimports += collect_submodules('tiktoken_ext')

# ── Binaries ───────────────────────────────────────────────────────────────
binaries = []

# Bundle ffmpeg.exe if present in project root
ffmpeg_exe = os.path.join(PROJECT_DIR, 'ffmpeg.exe')
if os.path.exists(ffmpeg_exe):
    binaries.append((ffmpeg_exe, '.'))

# ── Analysis ───────────────────────────────────────────────────────────────
a = Analysis(
    [os.path.join(PROJECT_DIR, 'run.py')],
    pathex=[PROJECT_DIR],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Viz / science (nao usados)
        'matplotlib',
        'PIL',
        'scipy',
        'pandas',
        'notebook',
        'IPython',
        'pytest',
        # torchvision e torchaudio nao sao necessarios para whisper
        'torchvision',
        'torchaudio',
        # tensorboard
        'tensorboard',
        'torch.utils.tensorboard',
    ],
    noarchive=False,
)

# ── Strip CUDA DLLs que whisper NAO precisa ────────────────────────────────
# torch_cuda.dll importa diretamente: cusparse, cufft, cusolver, cublas, cudnn, c10_cuda
# Portanto NAO podemos remover cusparse, cufft, cusolver (load-time deps)
# Podemos remover apenas DLLs que sao carregadas dinamicamente/opcionalmente:
_CUDA_EXCLUDE_PATTERNS = [
    r'cudnn_engines_precompiled',    # ~562 MB - pre-compiled kernels
    r'cudnn_adv',                     # ~230 MB - advanced ops (RNN training)
    r'cudnn_heuristic',               # ~82 MB  - training heuristics
    r'cudnn_engines_runtime_compiled', # ~6 MB   - runtime compilation
    r'cusolverMg',                    # ~174 MB - multi-GPU solver (nao temos multi-GPU)
    r'nvrtc',                         # ~39+7 MB - runtime compilation
    r'caffe2_nvrtc',                  # ~0 MB   - caffe2 nvrtc bridge
    r'cufftw',                        # ~0.3 MB - FFTW compat wrapper
]
_cuda_re = re.compile('|'.join(_CUDA_EXCLUDE_PATTERNS), re.IGNORECASE)

_original_binaries = a.binaries
a.binaries = [b for b in _original_binaries if not _cuda_re.search(b[0])]

_removed = len(_original_binaries) - len(a.binaries)
if _removed:
    print(f"[portable_build.spec] Removed {_removed} unnecessary CUDA DLLs to reduce size")

pyz = PYZ(a.pure)

# ── EXE ────────────────────────────────────────────────────────────────────
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Transcrito',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # upx=True pode remover o icone embutido no bootloader
    console=False,  # GUI app (no terminal window)
    icon=os.path.join(PROJECT_DIR, 'transcrito.ico'),
)

# ── COLLECT (one-folder mode) ─────────────────────────────────────────────
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='portable_build',
)
