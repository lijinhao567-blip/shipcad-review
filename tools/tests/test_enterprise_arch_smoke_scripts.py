from pathlib import Path


YOLO_SCRIPT = Path("deploy/run-real-yolo-smoke.ps1")
OCR_SCRIPT = Path("deploy/run-real-ocr-smoke.ps1")
PADDLEOCR_SCRIPT = Path("deploy/run-paddleocr-smoke.ps1")
OCR_QUALITY_SCRIPT = Path("deploy/run-ocr-quality-smoke.ps1")
MULTIMODAL_SCRIPT = Path("deploy/run-multimodal-demo-smoke.ps1")
REAL_MULTIMODAL_SCRIPT = Path("deploy/run-real-multimodal-worker-smoke.ps1")
REAL_MULTIMODAL_RUNNER = Path("tools/e2e/run_real_multimodal_worker_e2e.py")


def read_script(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_real_yolo_smoke_uses_repository_model_and_capabilities_check() -> None:
    text = read_script(YOLO_SCRIPT)

    assert "models\\shipcad-yolov8n-phase1.pt" in text
    assert "YOLO_MODEL_PATH" in text
    assert "YOLO_MODEL_ID" in text
    assert "/capabilities" in text
    assert "modelLoadable" in text
    assert "/detect" in text


def test_real_ocr_smoke_checks_tesseract_capability_and_uses_d_drive_temp() -> None:
    text = read_script(OCR_SCRIPT)

    assert "TESSERACT_CMD" in text
    assert "OCR_LANG" in text
    assert 'GetEnvironmentVariable("TESSERACT_CMD", "User")' in text
    assert '".run\\ocr-temp"' in text
    assert "$env:TEMP = $ocrTemp" in text
    assert "$env:TMP = $ocrTemp" in text
    assert "/capabilities" in text
    assert "commandAvailable" in text
    assert "/ocr" in text


def test_paddleocr_smoke_uses_paddle_environment_and_forces_engine() -> None:
    text = read_script(PADDLEOCR_SCRIPT)

    assert ".venv-paddleocr2\\Scripts\\python.exe" in text
    assert "OCR_ENGINE" in text
    assert "paddleocr" in text
    assert "/capabilities" in text
    assert "/ocr" in text
    assert "DRAWING NO: A22-001" in text


def test_ocr_quality_smoke_uses_paddleocr_and_70_percent_gate() -> None:
    text = read_script(OCR_QUALITY_SCRIPT)

    assert ".venv-paddleocr2\\Scripts\\python.exe" in text
    assert "OCR_ENGINE" in text
    assert "paddleocr" in text
    assert "OCR_PREPROCESS_PROFILES" in text
    assert "OCR_REGION_PROFILES" in text
    assert "bottom_right" in text
    assert "tools\\e2e\\run_ocr_quality_e2e.py" in text
    assert "[double]$MinScore = 0.70" in text


def test_multimodal_demo_smoke_wraps_existing_e2e_runner() -> None:
    text = read_script(MULTIMODAL_SCRIPT)

    assert "tools\\e2e\\run_multimodal_evidence_e2e.py" in text
    assert "--vision-port" in text
    assert "--ocr-port" in text
    assert "--no-mock-workers" in text


def test_real_multimodal_worker_smoke_uses_real_evidence_runner_and_symbol_fixture() -> None:
    script = read_script(REAL_MULTIMODAL_SCRIPT)
    runner = read_script(REAL_MULTIMODAL_RUNNER)

    assert "tools\\e2e\\run_real_multimodal_worker_e2e.py" in script
    assert "symbol_wrong_layer.dxf" in script
    assert "--require-yolo-evidence" in script
    assert "--require-ocr-step" in script
    assert '[ValidateSet("tesseract", "paddleocr")]' in script
    assert '[string]$OcrEngine = "tesseract"' in script
    assert 'if ($OcrEngine -eq "paddleocr")' in script
    assert "run-paddleocr-smoke.ps1" in script
    assert "run-real-ocr-smoke.ps1" in script

    assert "YOLO_SYMBOL" in runner
    assert "OCR_TEXT" in runner
    assert "YOLO_TITLE_BLOCK_CAD_MISSING" not in runner
    assert "OCR_PLACEHOLDER_TEXT" not in runner
