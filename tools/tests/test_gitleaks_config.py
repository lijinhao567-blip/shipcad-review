from pathlib import Path


def test_gitleaks_excludes_local_virtualenv_directories() -> None:
    config = Path(".gitleaks.toml").read_text(encoding="utf-8")

    assert r"(^|[\\/])\.venv([\\/]|$)" in config
    assert r"(^|[\\/])\.venv-paddleocr([\\/]|$)" in config
    assert r"(^|[\\/])\.venv-paddleocr2([\\/]|$)" in config
