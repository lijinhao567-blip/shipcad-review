from pathlib import Path

from tools.e2e.run_ocr_quality_e2e import (
    OcrCaseResult,
    OcrExpectation,
    choose_font_candidates,
    normalize_for_match,
    score_results,
)


def test_normalize_for_match_handles_cad_ocr_variants() -> None:
    assert normalize_for_match("DrawingNo：A22－OO1") == "DRAWINGNO:A22-001"
    assert normalize_for_match(": DRAW1NGN0: A22-REV-02") == "DRAWINGNO:A22-REV-02"
    assert normalize_for_match("REV： vI") == "REV:V1"
    assert normalize_for_match("待 定") == "待定"
    assert normalize_for_match("N0TE: WELDSYMB0LREQUIRED") == "NOTE:WELDSYMBOLREQUIRED"
    assert normalize_for_match("REV: REC0RD") == "REVISIONRECORD"
    assert normalize_for_match("REV: S10NREC0RD") == "REVISIONRECORD"


def test_score_results_counts_expected_text_hits() -> None:
    results = [
        OcrCaseResult(
            name="title",
            image=Path("title.png"),
            expected=[
                OcrExpectation("drawing-no", "DRAWING NO: A22-001"),
                OcrExpectation("revision", "REV: V1"),
            ],
            recognized_texts=["DRAWINGNO:A22-001", "REV: V1"],
            raw_regions=[],
        ),
        OcrCaseResult(
            name="placeholder",
            image=Path("placeholder.png"),
            expected=[OcrExpectation("placeholder", "TBD")],
            recognized_texts=["SOME NOTE"],
            raw_regions=[],
        ),
    ]

    summary = score_results(results)

    assert summary["hitCount"] == 2
    assert summary["expectedCount"] == 3
    assert summary["score"] == 0.6667
    assert summary["cases"][0]["hits"] == ["drawing-no", "revision"]
    assert summary["cases"][1]["misses"] == ["placeholder"]


def test_choose_font_candidates_prefers_chinese_fonts_for_chinese_text() -> None:
    candidates = choose_font_candidates(["状态: 待定"])

    assert candidates[0].name.lower() in {"simhei.ttf", "msyh.ttc", "simsun.ttc"}


def test_ocr_quality_script_contains_70_percent_gate() -> None:
    script = Path("tools/e2e/run_ocr_quality_e2e.py").read_text(encoding="utf-8")

    assert "--min-score" in script
    assert "0.70" in script
    assert "DRAWING NO: A22-001" in script
    assert "REV: V1" in script
    assert "TBD" in script
