from pathlib import Path


def test_start_dev_passes_backend_port_to_spring_boot() -> None:
    script = Path("deploy/start-dev.ps1").read_text(encoding="utf-8")
    backend_section = script.split('Start-ManagedProcess "backend"', 1)[1].split('if (-not $NoFrontend)', 1)[0]

    assert '"-Dspring-boot.run.arguments=--server.port=$BackendPort"' in backend_section


def test_start_dev_can_launch_paddleocr_gateway_from_isolated_venv() -> None:
    script = Path("deploy/start-dev.ps1").read_text(encoding="utf-8")

    assert '[ValidateSet("auto", "tesseract", "paddleocr")]' in script
    assert '[string]$OcrEngine = "auto"' in script
    assert '[string]$PaddleOcrLang = "ch"' in script
    assert '$paddleOcrPython = Join-Path $root ".venv-paddleocr2\\Scripts\\python.exe"' in script
    assert 'if ($OcrEngine -eq "paddleocr")' in script
    assert '$ocrPython = $paddleOcrPython' in script
    assert '$env:OCR_ENGINE = $OcrEngine' in script
    assert '$env:PADDLEOCR_LANG = $PaddleOcrLang' in script
    assert 'Start-ManagedProcess "ocr-worker" $ocrPython' in script


def test_start_dev_configures_repository_yolo_model_for_vision_worker() -> None:
    script = Path("deploy/start-dev.ps1").read_text(encoding="utf-8")

    assert '$yoloModelPath = Join-Path $root "models\\shipcad-yolov8n-phase1.pt"' in script
    assert '[string]$YoloModelId = "shipcad-yolov8n-phase1"' in script
    assert 'Assert-PathExists "YOLO model" $yoloModelPath' in script
    assert '$env:YOLO_MODEL_PATH = (Resolve-Path -LiteralPath $yoloModelPath).Path' in script
    assert '$env:YOLO_MODEL_ID = $YoloModelId' in script
    assert '$env:YOLO_MODEL_PATH = $previousYoloModelPath' in script
    assert '$env:YOLO_MODEL_ID = $previousYoloModelId' in script


def test_start_dev_port_preflight_only_blocks_listening_ports() -> None:
    script = Path("deploy/start-dev.ps1").read_text(encoding="utf-8")
    port_check = script.split("function Test-PortOpen", 1)[1].split("function Assert-PortFree", 1)[0]

    assert "Get-NetTCPConnection" in port_check
    assert "-State Listen" in port_check
    assert "LISTENING" in port_check
    assert "TcpClient" not in port_check
