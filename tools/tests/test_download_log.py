from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath
import subprocess
import sys

import pytest

from tools.environment.download_log import DEFAULT_LOG_PATH, DownloadLogEntry, append_download_log
from tools.environment.record_python_environment_downloads import record_environment_downloads


def test_default_download_log_path_is_desktop_chinese_filename() -> None:
    assert DEFAULT_LOG_PATH == Path("D:/Desktop/codex下载清单.md")


def test_appends_download_log_entry(tmp_path: Path) -> None:
    target = tmp_path / "codex下载清单.md"

    append_download_log(
        target,
        DownloadLogEntry(
            project="船舶 CAD 智能审图项目",
            name="测试下载",
            source="https://example.invalid/test.dxf",
            path="D:\\Desktop\\project\\.run\\test.dxf",
            purpose="验证下载清单格式",
            license_note="测试来源，不进入仓库",
            git_status="否，.run/ 已忽略",
            removable="可删除",
        ),
    )

    text = target.read_text(encoding="utf-8")
    assert "# 船舶 CAD 智能审图项目下载记录" in text
    assert "| 测试下载 | `https://example.invalid/test.dxf` |" in text
    assert "`D:\\Desktop\\project\\.run\\test.dxf`" in text


def test_rejects_c_drive_download_path(tmp_path: Path) -> None:
    target = tmp_path / "codex下载清单.md"

    try:
        append_download_log(
            target,
            DownloadLogEntry(
                project="船舶 CAD 智能审图项目",
                name="错误下载",
                source="https://example.invalid/file.zip",
                path="C:\\Users\\lenovo\\Downloads\\file.zip",
                purpose="不允许",
                license_note="测试",
                git_status="否",
                removable="可删除",
            ),
        )
    except ValueError as exc:
        assert "不得记录 C 盘下载路径" in str(exc)
    else:
        raise AssertionError("C drive path should be rejected")


@pytest.mark.parametrize(
    "project_root",
    [PureWindowsPath("D:/Desktop/shipcad-project"), PurePosixPath("D:/Desktop/shipcad-project")],
    ids=["windows-path", "posix-path"],
)
def test_records_python_environment_downloads(tmp_path: Path, project_root: PurePath) -> None:
    log = tmp_path / "codex下载清单.md"

    record_environment_downloads(
        project_root=project_root,
        profile="cuda128",
        log_path=log,
    )

    text = log.read_text(encoding="utf-8")
    assert "Python 虚拟环境" in text
    assert "pip 下载缓存" in text
    assert "PyTorch CUDA 12.8 wheel" in text
    assert f"`{project_root / '.venv'}`" in text
    assert f"`{project_root / '.tools' / 'pip-cache'}`" in text


def test_record_environment_downloads_script_runs_directly(tmp_path: Path) -> None:
    log = tmp_path / "codex下载清单.md"

    result = subprocess.run(
        [
            sys.executable,
            "tools/environment/record_python_environment_downloads.py",
            "--project-root",
            "D:/Desktop/shipcad-project",
            "--profile",
            "cpu",
            "--log-path",
            str(log),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    text = log.read_text(encoding="utf-8")
    assert "Python 虚拟环境" in text
    assert "pip 下载缓存" in text
