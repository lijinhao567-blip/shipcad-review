from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from cad_worker.app.dwg_adapter import DwgAdapterUnavailable, convert_dwg_to_dxf, parse_dwg


def test_dwg_adapter_reports_missing_libredwg(monkeypatch, tmp_path):
    monkeypatch.setenv("LIBREDWG_DWG2DXF_BIN", "definitely_missing_dwg2dxf")
    dwg = tmp_path / "sample.dwg"
    dwg.write_bytes(b"not a real dwg")

    with pytest.raises(DwgAdapterUnavailable, match="LibreDWG dwg2dxf was not found"):
        parse_dwg(dwg)


def test_dwg_adapter_keeps_full_dxf_structure(monkeypatch, tmp_path):
    executable = tmp_path / "dwg2dxf.exe"
    executable.write_bytes(b"test")
    dwg = tmp_path / "sample.dwg"
    dwg.write_bytes(b"test")
    output_dir = tmp_path / "converted"
    captured_command: list[str] = []

    monkeypatch.setattr(
        "cad_worker.app.dwg_adapter.shutil.which",
        lambda _converter: str(executable),
    )

    def fake_run(command, cwd, capture_output, text, check):
        captured_command.extend(command)
        Path(cwd, "sample.dxf").write_text("converted", encoding="ascii")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr("cad_worker.app.dwg_adapter.subprocess.run", fake_run)

    converted = convert_dwg_to_dxf(dwg, output_dir)

    assert converted == output_dir / "sample.dxf"
    assert "--overwrite" in captured_command
    assert "--minimal" not in captured_command
