from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_LOG_PATH = Path("D:/Desktop/codex下载清单.md")
PROJECT_SECTION = "# 船舶 CAD 智能审图项目下载记录"


@dataclass(frozen=True)
class DownloadLogEntry:
    project: str
    name: str
    source: str
    path: str
    purpose: str
    license_note: str
    git_status: str
    removable: str


def append_download_log(path: Path, entry: DownloadLogEntry) -> None:
    normalized_path = entry.path.replace("/", "\\")
    if normalized_path.upper().startswith("C:\\"):
        raise ValueError("不得记录 C 盘下载路径")

    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    if PROJECT_SECTION not in existing:
        existing = _with_project_section(existing)
    row = _markdown_row(entry)
    path.write_text(existing.rstrip() + "\n" + row, encoding="utf-8")


def _with_project_section(existing: str) -> str:
    prefix = existing.rstrip()
    if prefix:
        prefix += "\n\n---\n\n"
    return (
        prefix
        + PROJECT_SECTION
        + "\n\n"
        + "本节记录船舶 CAD 智能审图项目的下载、安装、自动缓存和外部数据拉取。\n\n"
        + "| 时间 | 项目 | 名称 | 来源 URL 或工具 | 实际位置 | 用途 | 许可证或来源说明 | 是否进入 Git | 是否可删除 |\n"
        + "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
    )


def _markdown_row(entry: DownloadLogEntry) -> str:
    timestamp = datetime.now(timezone.utc).astimezone().strftime(
        "%Y-%m-%d %H:%M:%S %z"
    )
    return (
        f"| {timestamp} | {entry.project} | {entry.name} | "
        f"`{entry.source}` | `{entry.path}` | {entry.purpose} | "
        f"{entry.license_note} | {entry.git_status} | {entry.removable} |\n"
    )
