from pathlib import Path


def test_start_dev_passes_backend_port_to_spring_boot() -> None:
    script = Path("deploy/start-dev.ps1").read_text(encoding="utf-8")
    backend_section = script.split('Start-ManagedProcess "backend"', 1)[1].split('if (-not $NoFrontend)', 1)[0]

    assert '"-Dspring-boot.run.arguments=--server.port=$BackendPort"' in backend_section
