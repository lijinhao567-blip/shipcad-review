from tools.environment.verify_python_environment import validate_environment


def valid_report() -> dict:
    return {
        "python": "3.13.3",
        "torch": "2.11.0+cu128",
        "torchvision": "0.26.0+cu128",
        "ultralytics": "8.4.61",
        "cudaAvailable": True,
        "cudaRuntime": "12.8",
        "gpuName": "NVIDIA GeForce RTX 4050 Laptop GPU",
    }


def test_accepts_valid_cuda128_environment() -> None:
    assert validate_environment(valid_report(), profile="cuda128") == []


def test_rejects_silent_cpu_fallback_for_cuda_profile() -> None:
    report = valid_report()
    report["torch"] = "2.11.0+cpu"
    report["cudaAvailable"] = False

    errors = validate_environment(report, profile="cuda128")

    assert "CUDA profile requires torch 2.11.0+cu128" in errors
    assert "CUDA profile requires torch.cuda.is_available() == True" in errors


def test_cpu_profile_does_not_require_cuda() -> None:
    report = valid_report()
    report.update(
        {
            "torch": "2.11.0",
            "torchvision": "0.26.0",
            "cudaAvailable": False,
            "cudaRuntime": "",
            "gpuName": "",
        }
    )

    assert validate_environment(report, profile="cpu") == []


def test_rejects_wrong_python_or_package_pair() -> None:
    report = valid_report()
    report["python"] = "3.12.9"
    report["torchvision"] = "0.25.0+cu128"

    errors = validate_environment(report, profile="cuda128")

    assert "Python 3.13 is required" in errors
    assert "torchvision 0.26.0+cu128 is required" in errors
