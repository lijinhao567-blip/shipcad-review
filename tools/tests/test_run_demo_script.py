from pathlib import Path


def test_run_demo_passes_mock_ports_to_golden_e2e() -> None:
    script = Path("deploy/run-demo.ps1").read_text(encoding="utf-8")

    golden_section = script.split("$goldenArgs = @(", 1)[1].split("& $python $goldenArgs", 1)[0]

    assert '"--mock-vision-port", "$VisionPort"' in golden_section
    assert '"--mock-ocr-port", "$OcrPort"' in golden_section
