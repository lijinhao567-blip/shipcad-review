from pathlib import Path


SCRIPT = Path("deploy/setup-python-env.ps1")


def test_setup_script_keeps_temp_and_cache_inside_project() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    assert '".run\\python-temp"' in text
    assert '".tools\\pip-cache"' in text
    assert "$env:TEMP = $tempRoot" in text
    assert "$env:TMP = $tempRoot" in text
    assert "$env:PIP_CACHE_DIR = $pipCache" in text


def test_setup_script_uses_explicit_cuda_wheels_and_verifier() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    assert "https://download.pytorch.org/whl/cu128" in text
    assert "torch==2.11.0+cu128" in text
    assert "torchvision==0.26.0+cu128" in text
    assert "tools\\environment\\verify_python_environment.py" in text
    assert "--profile" in text


def test_recreate_guard_only_targets_repository_venv() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    assert '$venvRoot = Join-Path $projectRoot ".venv"' in text
    assert "$resolvedVenv -ne $expectedVenv" in text
    assert "Refusing to remove an unexpected virtual environment path" in text


def test_setup_script_records_environment_downloads() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    assert "tools\\environment\\record_python_environment_downloads.py" in text
    assert '--log-path "D:\\Desktop\\codex下载清单.md"' in text
