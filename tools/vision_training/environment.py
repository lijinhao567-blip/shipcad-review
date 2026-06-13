from __future__ import annotations

import platform


def collect_environment() -> dict:
    import torch
    import ultralytics

    gpu_available = torch.cuda.is_available()
    gpu = {
        "available": gpu_available,
        "name": torch.cuda.get_device_name(0) if gpu_available else "",
        "memoryMiB": (
            round(torch.cuda.get_device_properties(0).total_memory / 1024 / 1024)
            if gpu_available
            else 0
        ),
        "cuda": torch.version.cuda or "",
    }
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "ultralytics": ultralytics.__version__,
        "torch": torch.__version__,
        "gpu": gpu,
    }
