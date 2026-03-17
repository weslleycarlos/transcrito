import os
import sys
import shutil
import urllib.request
import zipfile
import subprocess
from pathlib import Path

def setup_ffmpeg():
    project_dir = Path(__file__).parent.resolve()
    ffmpeg_exe = project_dir / "ffmpeg.exe"
    
    if ffmpeg_exe.exists():
        print("✅ FFmpeg already present in project root.")
        return True
    
    print("📥 FFmpeg not found. Downloading static build for Windows...")
    url = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
    zip_path = project_dir / "ffmpeg.zip"
    
    try:
        urllib.request.urlretrieve(url, zip_path)
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # Find the ffmpeg.exe inside the zip
            for member in zip_ref.namelist():
                if member.endswith("ffmpeg.exe"):
                    with zip_ref.open(member) as source, open(ffmpeg_exe, "wb") as target:
                        shutil.copyfileobj(source, target)
                    break
        
        zip_path.unlink()
        print("✅ FFmpeg downloaded and placed in project root.")
        return True
    except Exception as e:
        print(f"❌ Failed to download FFmpeg: {e}")
        print("Please download ffmpeg.exe manually and place it in the project directory.")
        return False

def check_dependencies():
    print("🔍 Checking dependencies...")
    try:
        import PyInstaller
        import flask
        import whisper
        import torch
        import webview
        print("✅ Core dependencies look good.")
    except ImportError:
        print("⚠️ Some dependencies are missing. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller", "pywebview"])

if __name__ == "__main__":
    check_dependencies()
    setup_ffmpeg()
    print("\n🚀 Ready to build! Run:")
    print("pyinstaller portable_build.spec")
