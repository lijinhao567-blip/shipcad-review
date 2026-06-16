from ocr_worker.app import main
from ocr_worker.app.main import parse_tesseract_tsv


def test_parse_tesseract_tsv_filters_blank_and_low_confidence_rows():
    output = "\n".join(
        [
            "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext",
            "5\t1\t1\t1\t1\t1\t10\t20\t30\t12\t92.3\tDRAWING",
            "5\t1\t1\t1\t1\t2\t50\t20\t20\t12\t41.0\tLOW",
            "5\t1\t1\t1\t1\t3\t80\t20\t20\t12\t95.0\t",
        ]
    )

    regions = parse_tesseract_tsv(output, 0.5, "eng")

    assert regions == [
        {
            "text": "DRAWING",
            "confidence": 0.923,
            "xyxy": [10.0, 20.0, 40.0, 32.0],
            "language": "eng",
        }
    ]


def test_run_tesseract_decodes_stdout_as_utf8_with_replacement(monkeypatch, tmp_path):
    captured = {}

    class Result:
        returncode = 0
        stdout = "level\ttext\n5\t中文"
        stderr = ""

    def fake_run(args, **kwargs):
        captured.update(kwargs)
        return Result()

    monkeypatch.setattr(main.subprocess, "run", fake_run)

    assert main.run_tesseract("tesseract", tmp_path / "sample.png") == Result.stdout
    assert captured["encoding"] == "utf-8"
    assert captured["errors"] == "replace"


def test_select_ocr_engines_defaults_to_paddle_then_tesseract(monkeypatch):
    monkeypatch.delenv("OCR_ENGINE", raising=False)

    engines = main.select_ocr_engines()

    assert [engine.name for engine in engines] == ["paddleocr", "tesseract"]


def test_select_ocr_engines_can_force_tesseract(monkeypatch):
    monkeypatch.setenv("OCR_ENGINE", "tesseract")

    engines = main.select_ocr_engines()

    assert [engine.name for engine in engines] == ["tesseract"]


def test_ocr_gateway_falls_back_when_primary_engine_fails(tmp_path):
    calls = []

    class FailingEngine:
        name = "paddleocr"
        language = "ch"
        available = True

        def recognize(self, image_path, min_confidence, image_size):
            calls.append(self.name)
            raise RuntimeError("paddle unavailable")

    class WorkingEngine:
        name = "tesseract"
        language = "eng"
        available = True

        def recognize(self, image_path, min_confidence, image_size):
            calls.append(self.name)
            return [{"text": "DRAWING", "confidence": 0.9, "xyxy": [1, 2, 3, 4], "language": self.language}]

    result = main.run_ocr_gateway([FailingEngine(), WorkingEngine()], tmp_path / "sample.png", 0.5, (100, 50))

    assert calls == ["paddleocr", "tesseract"]
    assert result["engine"] == "tesseract"
    assert result["fallbackFrom"] == ["paddleocr"]
    assert result["regions"][0]["text"] == "DRAWING"


def test_parse_paddleocr_legacy_result_extracts_text_scores_and_boxes():
    result = [
        [
            [
                [[34.0, 46.0], [482.0, 45.0], [482.0, 76.0], [34.0, 77.0]],
                ("DRAWINGNO:A22-001", 0.9953),
            ],
            [
                [[33.0, 121.0], [297.0, 121.0], [297.0, 154.0], [33.0, 154.0]],
                ("LOW", 0.4),
            ],
        ]
    ]

    regions = main.parse_paddleocr_result(result, 0.5, "ch")

    assert regions == [
        {
            "text": "DRAWINGNO:A22-001",
            "confidence": 0.9953,
            "xyxy": [34.0, 45.0, 482.0, 77.0],
            "language": "ch",
        }
    ]


def test_normalize_ocr_text_cleans_common_cad_field_variants():
    assert main.normalize_ocr_text(" DrawingNo：A22－OO1 ") == "DRAWING NO: A22-001"
    assert main.normalize_ocr_text(": DRAW1NGN0: A22-REV-02") == "DRAWING NO: A22-REV-02"
    assert main.normalize_ocr_text("REV: S10NREC0RD") == "REVISION RECORD"
    assert main.normalize_ocr_text("REV: REC0RD") == "REVISION RECORD"
    assert main.normalize_ocr_text("rev： vI") == "REV: V1"
    assert main.normalize_ocr_text("T B D") == "TBD"
    assert main.normalize_ocr_text("待 定") == "待定"


def test_merge_ocr_regions_deduplicates_normalized_text_and_keeps_highest_confidence():
    regions = [
        {"text": "DrawingNo:A22-OO1", "confidence": 0.72, "xyxy": [10, 10, 120, 30], "language": "ch"},
        {"text": "DRAWING NO: A22-001", "confidence": 0.91, "xyxy": [12, 11, 121, 31], "language": "ch"},
        {"text": "REV: V1", "confidence": 0.88, "xyxy": [10, 40, 80, 60], "language": "ch"},
    ]

    merged = main.merge_ocr_regions(regions)

    assert [region["text"] for region in merged] == ["DRAWING NO: A22-001", "REV: V1"]
    assert merged[0]["confidence"] == 0.91


def test_scale_region_to_original_image_maps_preprocessed_boxes_back():
    region = {"text": "REV: V1", "confidence": 0.9, "xyxy": [20, 40, 120, 80], "language": "ch"}

    mapped = main.scale_region_to_original_image(region, 2.0, "scale2_gray")

    assert mapped["xyxy"] == [10.0, 20.0, 60.0, 40.0]
    assert mapped["profile"] == "scale2_gray"


def test_scale_region_to_original_image_restores_crop_offset():
    region = {"text": "REV: V1", "confidence": 0.9, "xyxy": [20, 40, 120, 80], "language": "ch"}

    mapped = main.scale_region_to_original_image(region, 2.0, "bottom_right_scale2_gray", 300, 100)

    assert mapped["xyxy"] == [310.0, 120.0, 360.0, 140.0]
    assert mapped["cropOffset"] == {"x": 300, "y": 100}


def test_build_preprocessed_images_uses_configured_profiles(monkeypatch, tmp_path):
    from PIL import Image

    monkeypatch.setenv("OCR_PREPROCESS_PROFILES", "original,scale2_gray,scale3_binary")
    monkeypatch.setenv("OCR_REGION_PROFILES", "full")
    image = Image.new("RGB", (120, 40), "white")

    variants = main.build_preprocessed_images(image, tmp_path)

    assert [variant.name for variant in variants] == ["full_original", "full_scale2_gray", "full_scale3_binary"]
    assert [variant.scale for variant in variants] == [1.0, 2.0, 3.0]
    assert all(variant.path.exists() for variant in variants)


def test_build_preprocessed_images_can_crop_title_block_regions(monkeypatch, tmp_path):
    from PIL import Image

    monkeypatch.setenv("OCR_PREPROCESS_PROFILES", "original")
    monkeypatch.setenv("OCR_REGION_PROFILES", "full,bottom_right,bottom_band,right_band")
    image = Image.new("RGB", (1000, 600), "white")

    variants = main.build_preprocessed_images(image, tmp_path)

    assert [variant.name for variant in variants] == [
        "full_original",
        "bottom_right_original",
        "bottom_band_original",
        "right_band_original",
    ]
    assert (variants[1].offset_x, variants[1].offset_y) == (500, 300)
    assert (variants[2].offset_x, variants[2].offset_y) == (0, 390)
    assert (variants[3].offset_x, variants[3].offset_y) == (600, 0)


def test_ocr_gateway_with_preprocessing_falls_back_when_primary_returns_no_regions(tmp_path):
    calls = []
    variants = [
        main.PreprocessedImage("original", tmp_path / "original.png", 1.0),
        main.PreprocessedImage("scale2_gray", tmp_path / "scale2_gray.png", 2.0),
    ]
    for variant in variants:
        variant.path.write_text("image", encoding="utf-8")

    class EmptyEngine:
        name = "paddleocr"
        language = "ch"
        available = True

        def recognize(self, image_path, min_confidence, image_size):
            calls.append((self.name, image_path.name))
            return []

    class WorkingEngine:
        name = "tesseract"
        language = "eng"
        available = True

        def recognize(self, image_path, min_confidence, image_size):
            calls.append((self.name, image_path.name))
            return [{"text": "DrawingNo:A22-OO1", "confidence": 0.83, "xyxy": [20, 40, 120, 80], "language": self.language}]

    result = main.run_ocr_gateway_with_preprocessing([EmptyEngine(), WorkingEngine()], variants, 0.5, (100, 50))

    assert result["engine"] == "tesseract"
    assert result["fallbackFrom"] == ["paddleocr"]
    assert result["regions"][0]["text"] == "DRAWING NO: A22-001"
    assert result["regions"][0]["xyxy"] == [10.0, 20.0, 60.0, 40.0]
