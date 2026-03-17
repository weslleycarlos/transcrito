import os
import torch
import logging
import ctypes
from typing import Dict, Any

logger = logging.getLogger(__name__)

class HardwareOptimizer:
    @staticmethod
    def get_system_ram_gb() -> float:
        """Get total system RAM in GB using WinAPI to avoid extra dependencies."""
        try:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            return stat.ullTotalPhys / (1024**3)
        except Exception as e:
            logger.warning(f"Could not detect RAM via WinAPI: {e}. Falling back to 8GB estimation.")
            return 8.0

    @staticmethod
    def get_gpu_vram_gb() -> float:
        """Get total GPU VRAM in GB if CUDA is available."""
        if torch.cuda.is_available():
            try:
                return torch.cuda.get_device_properties(0).total_memory / (1024**3)
            except Exception as e:
                logger.warning(f"Could not detect GPU VRAM: {e}")
        return 0.0

    @classmethod
    def recommend_settings(cls) -> Dict[str, Any]:
        """Recommend Whisper models based on detected hardware."""
        gpu_vram = cls.get_gpu_vram_gb()
        ram = cls.get_system_ram_gb()
        
        has_cuda = gpu_vram > 0
        device = "cuda" if has_cuda else "cpu"
        
        # Recommendations
        if has_cuda:
            if gpu_vram < 2:
                fast = "tiny"
                quality = "base"
            elif gpu_vram < 5:
                fast = "base"
                quality = "small"
            elif gpu_vram < 8:
                fast = "small"
                quality = "medium"
            else:
                fast = "medium"
                quality = "large"
        else:
            # CPU fallback
            if ram < 8:
                fast = "tiny"
                quality = "base"
            elif ram < 16:
                fast = "base"
                quality = "small"
            else:
                fast = "small"
                quality = "medium"

        return {
            "device": device,
            "fast_model": fast,
            "quality_model": quality,
            "gpu_vram_gb": round(gpu_vram, 2),
            "ram_gb": round(ram, 2)
        }

    @classmethod
    def get_system_stats(cls) -> Dict[str, Any]:
        """Returns raw system stats for UI visualization."""
        gpu_vram = cls.get_gpu_vram_gb()
        ram = cls.get_system_ram_gb()
        
        gpu_info = None
        if torch.cuda.is_available():
            props = torch.cuda.get_device_properties(0)
            gpu_info = {
                "model": props.name,
                "vram_gb": round(props.total_memory / (1024**3), 2)
            }
            
        return {
            "ram_gb": round(ram, 2),
            "gpu": gpu_info,
            "device": "cuda" if gpu_vram > 0 else "cpu"
        }

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    recommendations = HardwareOptimizer.recommend_settings()
    print("Detected Hardware & Recommendations:")
    for k, v in recommendations.items():
        print(f"  {k}: {v}")
