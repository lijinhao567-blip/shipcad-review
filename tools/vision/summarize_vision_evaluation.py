from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def build_summary(metrics_root: Path, public_manifest_path: Path) -> str:
    synthetic_metrics = load_metrics(metrics_root / "synthetic-test" / "metrics.json")
    public_metrics = load_metrics(metrics_root / "public-test" / "metrics.json")
    public_manifest = json.loads(public_manifest_path.read_text(encoding="utf-8"))
    public_samples = public_manifest.get("samples", [])
    repositories = sorted({value(sample.get("sourceRepository")) for sample in public_samples if sample.get("sourceRepository")})
    licenses = sorted({value(sample.get("license")) for sample in public_samples if sample.get("license")})
    class_counts = Counter(
        class_name
        for sample in public_samples
        for class_name in sample.get("classesPresent", [])
    )

    lines = [
        "# YOLOv8 Phase 1 当前评估摘要",
        "",
        "## 数据来自哪里",
        "",
        "- 合成数据：来自本项目 `tools/datasets/generate_vision_dataset.py` 和 `datasets/vision/generation.json` 的确定性 CAD 图纸生成器，完整运行产物在 `.run/vision-dataset/`，不进入 Git。它用于验证数据链路、标签契约、训练/评估流程和 Worker 集成。",
        f"- 公开测试数据：来自 manifest `{public_manifest_path.as_posix()}`，当前样本数 {len(public_samples)}，scope 为 `{value(public_manifest.get('scope'))}`。",
        f"- 公开来源仓库：{', '.join(repositories) if repositories else '-'}。",
        f"- 公开数据许可证：{', '.join(licenses) if licenses else '-'}；当前采取 manifest-only 方式记录来源，运行数据在 `.run/public-vision-test/`。",
        f"- 公开集已标注类别计数：{inline_counts(class_counts)}。",
        "",
        "## 当前指标",
        "",
        "| 数据域 | 用途 | Precision | Recall | mAP50 | mAP50-95 | Manifest SHA-256 |",
        "|---|---|---:|---:|---:|---:|---|",
        domain_row(synthetic_metrics, "合成测试集，验证工程链路和标签一致性"),
        domain_row(public_metrics, "公开工程图测试集，观察域差距"),
        "",
        "### Public Test 按类别",
        "",
        "| 类别 | 状态 | Precision | Recall | mAP50 | mAP50-95 |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for class_name, values in sorted(public_metrics.get("classes", {}).items()):
        lines.append(
            "| "
            + " | ".join([
                class_name,
                value(values.get("status")),
                metric(values.get("precision")),
                metric(values.get("recall")),
                metric(values.get("mAP50")),
                metric(values.get("mAP50_95")),
            ])
            + " |"
        )
    lines.extend([
        "",
        "## 结论边界",
        "",
        "- 合成集指标很高，说明当前模型能学习并复现我们的合成符号分布。",
        "- 公开测试集当前 `title_block` 指标为 0，说明模型对未见过的公开工程图存在明显域差距。",
        "- 合成数据和公开测试数据必须分开报告，不能混合成一个总体准确率。",
        "- 当前 YOLO 可作为演示级视觉证据链能力，但不能宣称真实船舶图纸识别准确。",
        "",
        "## 下一步建议",
        "",
        "1. 先扩充公开可授权 DXF 的人工复核标注，至少覆盖 title_block、revision_block、welding_symbol、section_marker。",
        "2. 基于 public false negatives 做标题栏尺度、线宽、布局、图框样式增强。",
        "3. 继续保持 synthetic-val、synthetic-test、public-test 分域验收，避免用合成高分掩盖真实域差距。",
    ])
    return "\n".join(lines) + "\n"


def load_metrics(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"metrics file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def domain_row(metrics: dict, purpose: str) -> str:
    overall = metrics.get("overall", {})
    return (
        f"| {value(metrics.get('domain'))} | {purpose} | "
        f"{metric(overall.get('metrics/precision(B)'))} | "
        f"{metric(overall.get('metrics/recall(B)'))} | "
        f"{metric(overall.get('metrics/mAP50(B)'))} | "
        f"{metric(overall.get('metrics/mAP50-95(B)'))} | "
        f"`{value(metrics.get('datasetManifestSha256'))}` |"
    )


def inline_counts(counts: Counter[str]) -> str:
    if not counts:
        return "-"
    return ", ".join(f"{key}={counts[key]}" for key in sorted(counts))


def metric(raw: object) -> str:
    return "n/a" if raw is None else f"{float(raw):.4f}"


def value(raw: object) -> str:
    if raw is None:
        return "-"
    text = str(raw)
    return text if text.strip() else "-"


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize existing YOLO evaluation outputs without re-running training.")
    parser.add_argument("--metrics-root", type=Path, default=ROOT / ".run" / "vision-training" / "phase1-evaluation")
    parser.add_argument("--public-manifest", type=Path, default=ROOT / "datasets" / "vision" / "public_test_manifest.json")
    parser.add_argument("--output", type=Path, default=ROOT / ".run" / "vision-training" / "phase1-evaluation-summary.md")
    args = parser.parse_args()

    summary = build_summary(args.metrics_root, args.public_manifest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(summary, encoding="utf-8")
    print(f"Vision evaluation summary written: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
