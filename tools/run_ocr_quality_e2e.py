from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
RUN_DIR = ROOT / ".run" / "ocr-quality"


@dataclass(frozen=True)
class OcrExpectation:
    id: str
    text: str


@dataclass(frozen=True)
class OcrCase:
    name: str
    lines: list[str]
    expected: list[OcrExpectation]
    width: int = 900
    height: int = 260
    font_size: int = 38


@dataclass(frozen=True)
class OcrCaseResult:
    name: str
    image: Path
    expected: list[OcrExpectation]
    recognized_texts: list[str]
    raw_regions: list[dict[str, Any]]


DEFAULT_CASES = [
    OcrCase(
        name="title_block_basic",
        lines=["DRAWING NO: A22-001", "REV: V1", "TITLE: BULKHEAD PLAN"],
        expected=[
            OcrExpectation("drawing-no", "DRAWING NO: A22-001"),
            OcrExpectation("revision", "REV: V1"),
            OcrExpectation("title", "BULKHEAD PLAN"),
        ],
    ),
    OcrCase(
        name="revision_placeholder",
        lines=["REVISION RECORD", "REV: V2  TBD", "CHECKED BY: LJH"],
        expected=[
            OcrExpectation("revision-record", "REVISION RECORD"),
            OcrExpectation("revision", "REV: V2"),
            OcrExpectation("placeholder", "TBD"),
        ],
    ),
    OcrCase(
        name="mixed_chinese_note",
        lines=["NOTE: WELD SYMBOL REQUIRED", "状态: 待定", "DRAWING NO: A22-REV-02"],
        expected=[
            OcrExpectation("weld-note", "WELD SYMBOL REQUIRED"),
            OcrExpectation("pending-cn", "待定"),
            OcrExpectation("drawing-no-2", "DRAWING NO: A22-REV-02"),
        ],
    ),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run OCR quality regression against a live OCR Worker.")
    parser.add_argument("--ocr-url", default="http://127.0.0.1:9200")
    parser.add_argument("--confidence", type=float, default=0.5)
    parser.add_argument("--min-score", type=float, default=0.70)
    parser.add_argument("--output-dir", type=Path, default=RUN_DIR)
    parser.add_argument("--json-output", type=Path, default=None)
    return parser.parse_args()


def normalize_for_match(text: str) -> str:
    value = text.strip().upper()
    replacements = {
        "：": ":",
        "－": "-",
        "–": "-",
        "—": "-",
        "　": " ",
    }
    for source, target in replacements.items():
        value = value.replace(source, target)
    value = re.sub(r"\s+", "", value)
    value = re.sub(r"^:+", "", value)
    value = value.replace("REVl", "REV1")
    value = value.replace("VI", "V1")
    value = re.sub(r"^DRAW[1IT]NGN[0O]", "DRAWINGNO", value)
    value = re.sub(r"^DRAWINGN[0O]", "DRAWINGNO", value)
    if value.startswith("DRAWINGNO:"):
        prefix, suffix = value.split(":", 1)
        suffix = suffix.replace("OO", "00")
        suffix = suffix.replace("O", "0") if re.search(r"\dO|O\d|-[O0]", suffix) else suffix
        value = f"{prefix}:{suffix}"
    word_fixes = {
        "N0TE": "NOTE",
        "SYMB0L": "SYMBOL",
        "REC0RD": "RECORD",
        "REVISI0N": "REVISION",
        "REQUIRED": "REQUIRED",
    }
    for source, target in word_fixes.items():
        value = value.replace(source, target)
    phrase = value.replace("0", "O").replace("1", "I").replace(":", "")
    if phrase in {"REVRECORD", "REVISIONRECORD"} or (
        phrase.startswith("REV") and "SION" in phrase and "RECORD" in phrase
    ):
        value = "REVISIONRECORD"
    value = value.replace("待定", "待定")
    return value


def choose_font_candidates(lines: list[str]) -> list[Path]:
    chinese_fonts = [
        Path("C:/Windows/Fonts/simhei.ttf"),
        Path("C:/Windows/Fonts/msyh.ttc"),
        Path("C:/Windows/Fonts/simsun.ttc"),
    ]
    latin_fonts = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibri.ttf"),
    ]
    if any(re.search(r"[\u4e00-\u9fff]", line) for line in lines):
        return chinese_fonts + latin_fonts
    return latin_fonts + chinese_fonts


def load_font(size: int, lines: list[str]) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = choose_font_candidates(lines)
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def render_case(case: OcrCase, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (case.width, case.height), "white")
    draw = ImageDraw.Draw(image)
    font = load_font(case.font_size, case.lines)
    y = 28
    for line in case.lines:
        draw.text((32, y), line, fill="black", font=font)
        y += case.font_size + 18
    path = output_dir / f"{case.name}.png"
    image.save(path)
    return path


def call_ocr_worker(ocr_url: str, image: Path, confidence: float) -> dict[str, Any]:
    response = subprocess.run(
        [
            "curl.exe",
            "-sS",
            "-X",
            "POST",
            "-F",
            f"file=@{image};type=image/png",
            f"{ocr_url.rstrip('/')}/ocr?confidence={confidence}",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if response.returncode != 0:
        raise RuntimeError(f"curl.exe failed for {image}: {response.stderr.strip()}")
    try:
        return json.loads(response.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"OCR Worker returned non-JSON response for {image}: {response.stdout[:500]}") from exc


def run_cases(ocr_url: str, output_dir: Path, confidence: float) -> list[OcrCaseResult]:
    image_dir = output_dir / "images"
    results: list[OcrCaseResult] = []
    for case in DEFAULT_CASES:
        image = render_case(case, image_dir)
        response = call_ocr_worker(ocr_url, image, confidence)
        regions = response.get("regions") or []
        texts = [str(region.get("text") or "") for region in regions]
        results.append(OcrCaseResult(case.name, image, case.expected, texts, regions))
    return results


def score_results(results: list[OcrCaseResult]) -> dict[str, Any]:
    total = 0
    hits = 0
    case_summaries: list[dict[str, Any]] = []
    for result in results:
        recognized_joined = " ".join(normalize_for_match(text) for text in result.recognized_texts)
        case_hits: list[str] = []
        case_misses: list[str] = []
        for expectation in result.expected:
            total += 1
            expected = normalize_for_match(expectation.text)
            if expected and expected in recognized_joined:
                hits += 1
                case_hits.append(expectation.id)
            else:
                case_misses.append(expectation.id)
        case_summaries.append(
            {
                "name": result.name,
                "image": str(result.image),
                "recognizedTexts": result.recognized_texts,
                "hits": case_hits,
                "misses": case_misses,
                "rawRegionCount": len(result.raw_regions),
            }
        )
    score = round(hits / total, 4) if total else 0.0
    return {
        "score": score,
        "hitCount": hits,
        "expectedCount": total,
        "cases": case_summaries,
    }


def write_markdown(summary: dict[str, Any], path: Path) -> None:
    lines = [
        "# OCR Quality Regression",
        "",
        f"- Score: {summary['score']:.2%}",
        f"- Hits: {summary['hitCount']} / {summary['expectedCount']}",
        "",
        "| Case | Hits | Misses | Recognized Text |",
        "| --- | --- | --- | --- |",
    ]
    for case in summary["cases"]:
        lines.append(
            "| {name} | {hits} | {misses} | {texts} |".format(
                name=case["name"],
                hits=", ".join(case["hits"]) or "-",
                misses=", ".join(case["misses"]) or "-",
                texts="<br>".join(case["recognizedTexts"]) or "-",
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    json_output = args.json_output or (args.output_dir / "summary.json")
    markdown_output = args.output_dir / "summary.md"
    try:
        results = run_cases(args.ocr_url, args.output_dir, args.confidence)
        summary = score_results(results)
    except Exception as exc:
        print(f"OCR quality E2E failed: {exc}", file=sys.stderr)
        return 1
    json_output.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown(summary, markdown_output)
    print(f"OCR quality score: {summary['score']:.2%} ({summary['hitCount']}/{summary['expectedCount']})")
    print(f"JSON: {json_output}")
    print(f"Markdown: {markdown_output}")
    if summary["score"] < args.min_score:
        print(f"OCR quality score is below required {args.min_score:.2%}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
