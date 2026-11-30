from __future__ import annotations

import argparse
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.environment.download_log import DEFAULT_LOG_PATH, DownloadLogEntry, append_download_log


PROJECT = "船舶 CAD 智能审图项目"


def record_environment_downloads(
    *,
    project_root: Path,
    profile: str,
    log_path: Path,
) -> None:
    entries = [
        DownloadLogEntry(
            project=PROJECT,
            name="Python 虚拟环境",
            source=(
                "pip install -r cad_worker/requirements.txt "
                "-r vision_worker/requirements.txt -r ocr_worker/requirements.txt"
            ),
            path=str(project_root / ".venv"),
            purpose="CAD Worker、Vision Worker、OCR Worker、测试和训练运行环境",
            license_note="各依赖按自身许可证，详见 THIRD_PARTY_LICENSES.md",
            git_status="否，.venv/ 已忽略",
            removable="可删除；可用 deploy/setup-python-env.ps1 重建",
        ),
        DownloadLogEntry(
            project=PROJECT,
            name="pip 下载缓存",
            source="pip cache controlled by PIP_CACHE_DIR",
            path=str(project_root / ".tools" / "pip-cache"),
            purpose="缓存 Python 包和 PyTorch wheel，减少重复联网下载",
            license_note="各依赖按自身许可证，详见 THIRD_PARTY_LICENSES.md",
            git_status="否，.tools/ 已忽略",
            removable="可删除；下次安装会重新下载",
        ),
    ]
    if profile == "cuda128":
        entries.append(
            DownloadLogEntry(
                project=PROJECT,
                name="PyTorch CUDA 12.8 wheel",
                source="https://download.pytorch.org/whl/cu128",
                path=str(project_root / ".tools" / "pip-cache"),
                purpose="本地 NVIDIA GPU 训练与推理运行时",
                license_note=(
                    "PyTorch/TorchVision BSD-3-Clause；"
                    "CUDA wheel 来自 PyTorch 官方索引"
                ),
                git_status="否，.tools/ 已忽略",
                removable="可删除；下次 CUDA 环境安装会重新下载",
            )
        )
    for entry in entries:
        append_download_log(log_path, entry)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--profile", choices=("cpu", "cuda128"), required=True)
    parser.add_argument("--log-path", type=Path, default=DEFAULT_LOG_PATH)
    args = parser.parse_args()
    record_environment_downloads(
        project_root=args.project_root.resolve(),
        profile=args.profile,
        log_path=args.log_path,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
