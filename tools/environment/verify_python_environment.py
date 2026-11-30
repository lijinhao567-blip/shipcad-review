from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys


PROFILES = ("cpu", "cuda128")


def collect_environment() -> dict:
    import torch
    import torchvision
    import ultralytics

    cuda_available = torch.cuda.is_available()
    return {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "ultralytics": ultralytics.__version__,
        "cudaAvailable": cuda_available,
        "cudaRuntime": torch.version.cuda or "",
        "gpuName": torch.cuda.get_device_name(0) if cuda_available else "",
    }


def validate_environment(report: dict, *, profile: str) -> list[str]:
    if profile not in PROFILES:
        raise ValueError(f"unsupported environment profile: {profile}")

    errors: list[str] = []
    if not str(report["python"]).startswith("3.13."):
        errors.append("Python 3.13 is required")

    if profile == "cuda128":
        if report["torch"] != "2.11.0+cu128":
            errors.append("CUDA profile requires torch 2.11.0+cu128")
        if report["torchvision"] != "0.26.0+cu128":
            errors.append("torchvision 0.26.0+cu128 is required")
        if report["cudaRuntime"] != "12.8":
            errors.append("CUDA profile requires CUDA runtime 12.8")
        if report["cudaAvailable"] is not True:
            errors.append(
                "CUDA profile requires torch.cuda.is_available() == True"
            )
        if not str(report["gpuName"]).strip():
            errors.append("CUDA profile requires a detected GPU name")
    else:
        if not str(report["torch"]).startswith("2.11.0"):
            errors.append("torch 2.11.0 is required")
        if not str(report["torchvision"]).startswith("0.26.0"):
            errors.append("torchvision 0.26.0 is required")
    return errors


def pip_check() -> tuple[int, str]:
    result = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True,
        text=True,
        check=False,
    )
    output = (result.stdout + result.stderr).strip()
    return result.returncode, output


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=PROFILES, required=True)
    args = parser.parse_args()

    report = collect_environment()
    pip_status, pip_output = pip_check()
    report["pipCheck"] = pip_output
    errors = validate_environment(report, profile=args.profile)
    if pip_status != 0:
        errors.append("pip check failed")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
