from __future__ import annotations

import csv
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Protocol

from fastapi import FastAPI, File, HTTPException, UploadFile
from PIL import Image, ImageEnhance, ImageFilter


app = FastAPI(title="ShipCAD OCR Worker", version="0.1.0")

SUPPORTED_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/capabilities")
def capabilities() -> dict:
    engines = select_ocr_engines()
    return {
        "engine": "gateway",
        "defaultEngine": engines[0].name if engines else "",
        "engines": [engine.capability() for engine in engines],
        "command": tesseract_command(),
        "commandAvailable": command_available(tesseract_command()),
        "language": paddle_language() if engines and engines[0].name == "paddleocr" else ocr_language(),
        "preprocessProfiles": ocr_preprocess_profiles(),
        "outputs": ["text", "bounding_box", "confidence", "image_size", "profile"],
    }


@app.post("/ocr")
async def recognize(file: UploadFile = File(...), confidence: float = 0.5) -> dict:
    if confidence < 0 or confidence > 1:
        raise HTTPException(status_code=400, detail="confidence must be between 0 and 1.")
    if not file.filename or not file.filename.lower().endswith(SUPPORTED_IMAGE_EXTENSIONS):
        raise HTTPException(status_code=400, detail="Only PNG and JPG images are supported.")
    payload = await file.read()
    if len(payload) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image exceeds 20MB limit.")

    temp_path: Path | None = None
    try:
        image = Image.open(BytesIO(payload)).convert("RGB")
        width, height = image.size
        temp_dir = Path(tempfile.mkdtemp(prefix="shipcad-ocr-"))
        temp_path = temp_dir
        variants = build_preprocessed_images(image, temp_dir)
        result = run_ocr_gateway_with_preprocessing(select_ocr_engines(), variants, confidence, image.size)
        return {
            **result,
            "imageWidth": width,
            "imageHeight": height,
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"OCR recognition failed: {exc}") from exc
    finally:
        if temp_path is not None:
            if temp_path.is_dir():
                shutil.rmtree(temp_path, ignore_errors=True)
            else:
                temp_path.unlink(missing_ok=True)


def tesseract_command() -> str:
    return os.getenv("TESSERACT_CMD", "tesseract")


def ocr_language() -> str:
    return os.getenv("OCR_LANG", "eng")


def paddle_language() -> str:
    return os.getenv("PADDLEOCR_LANG", "ch")


def ocr_preprocess_profiles() -> list[str]:
    configured = os.getenv("OCR_PREPROCESS_PROFILES", "original,scale2_gray,scale3_binary")
    profiles = [profile.strip() for profile in configured.split(",") if profile.strip()]
    return profiles or ["original"]


def command_available(command: str) -> bool:
    path = Path(command)
    return path.exists() or shutil.which(command) is not None


class OcrEngine(Protocol):
    name: str
    language: str
    available: bool

    def recognize(self, image_path: Path, min_confidence: float, image_size: tuple[int, int]) -> list[dict]:
        ...

    def capability(self) -> dict:
        ...


@dataclass
class TesseractOcrEngine:
    command: str
    language: str
    name: str = "tesseract"

    @property
    def available(self) -> bool:
        return command_available(self.command)

    def recognize(self, image_path: Path, min_confidence: float, image_size: tuple[int, int]) -> list[dict]:
        if not self.available:
            raise RuntimeError(f"Tesseract OCR is not configured or not found: {self.command}")
        output = run_tesseract(self.command, image_path)
        return parse_tesseract_tsv(output, min_confidence, self.language)

    def capability(self) -> dict:
        return {
            "engine": self.name,
            "license": "Apache-2.0",
            "command": self.command,
            "available": self.available,
            "language": self.language,
        }


@dataclass
class PaddleOcrEngine:
    language: str
    name: str = "paddleocr"

    @property
    def available(self) -> bool:
        try:
            import paddleocr  # noqa: F401
        except Exception:
            return False
        return True

    def recognize(self, image_path: Path, min_confidence: float, image_size: tuple[int, int]) -> list[dict]:
        if not self.available:
            raise RuntimeError("PaddleOCR is not installed in this OCR Worker environment")
        return run_paddleocr(image_path, min_confidence, self.language)

    def capability(self) -> dict:
        return {
            "engine": self.name,
            "license": "Apache-2.0",
            "available": self.available,
            "language": self.language,
            "role": "primary",
        }


@dataclass(frozen=True)
class PreprocessedImage:
    name: str
    path: Path
    scale: float
    offset_x: int = 0
    offset_y: int = 0


def select_ocr_engines() -> list[OcrEngine]:
    configured = os.getenv("OCR_ENGINE", "auto").strip().lower()
    tesseract = TesseractOcrEngine(tesseract_command(), ocr_language())
    paddle = PaddleOcrEngine(paddle_language())
    if configured == "tesseract":
        return [tesseract]
    if configured in {"paddle", "paddleocr"}:
        return [paddle]
    return [paddle, tesseract]


def run_ocr_gateway(
    engines: list[OcrEngine],
    image_path: Path,
    min_confidence: float,
    image_size: tuple[int, int],
) -> dict:
    failed: list[str] = []
    errors: list[str] = []
    for engine in engines:
        if not engine.available:
            failed.append(engine.name)
            errors.append(f"{engine.name}: unavailable")
            continue
        try:
            return {
                "regions": engine.recognize(image_path, min_confidence, image_size),
                "engine": engine.name,
                "language": engine.language,
                "fallbackFrom": failed,
            }
        except Exception as exc:
            failed.append(engine.name)
            errors.append(f"{engine.name}: {exc}")
    raise RuntimeError("All OCR engines failed: " + "; ".join(errors))


def run_ocr_gateway_with_preprocessing(
    engines: list[OcrEngine],
    images: list[PreprocessedImage],
    min_confidence: float,
    image_size: tuple[int, int],
) -> dict:
    failed: list[str] = []
    errors: list[str] = []
    for engine in engines:
        if not engine.available:
            failed.append(engine.name)
            errors.append(f"{engine.name}: unavailable")
            continue
        engine_regions: list[dict] = []
        engine_errors: list[str] = []
        for item in images:
            try:
                recognized = engine.recognize(item.path, min_confidence, scaled_image_size(image_size, item.scale))
                engine_regions.extend(
                    scale_region_to_original_image(region, item.scale, item.name, item.offset_x, item.offset_y)
                    for region in recognized
                )
            except Exception as exc:
                engine_errors.append(f"{item.name}: {exc}")
        merged = merge_ocr_regions(engine_regions)
        if merged:
            return {
                "regions": merged,
                "engine": engine.name,
                "language": engine.language,
                "fallbackFrom": failed,
                "preprocessProfiles": [item.name for item in images],
            }
        failed.append(engine.name)
        detail = "; ".join(engine_errors) if engine_errors else "no regions"
        errors.append(f"{engine.name}: {detail}")
    raise RuntimeError("All OCR engines failed: " + "; ".join(errors))


def scaled_image_size(image_size: tuple[int, int], scale: float) -> tuple[int, int]:
    return (max(1, int(image_size[0] * scale)), max(1, int(image_size[1] * scale)))


def build_preprocessed_images(image: Image.Image, output_dir: Path) -> list[PreprocessedImage]:
    output_dir.mkdir(parents=True, exist_ok=True)
    variants: list[PreprocessedImage] = []
    for region_name, region_image, offset_x, offset_y in build_ocr_regions(image):
        for profile in ocr_preprocess_profiles():
            name = f"{region_name}_{profile}"
            processed, scale = preprocess_image(region_image, profile)
            path = output_dir / f"{safe_profile_name(name)}.png"
            processed.save(path)
            variants.append(PreprocessedImage(name, path, scale, offset_x, offset_y))
    return variants


def ocr_region_profiles() -> list[str]:
    configured = os.getenv("OCR_REGION_PROFILES", "full,bottom_right,bottom_band,right_band")
    profiles = [profile.strip() for profile in configured.split(",") if profile.strip()]
    return profiles or ["full"]


def build_ocr_regions(image: Image.Image) -> list[tuple[str, Image.Image, int, int]]:
    width, height = image.size
    regions: list[tuple[str, Image.Image, int, int]] = []
    for profile in ocr_region_profiles():
        box = region_box(profile, width, height)
        if box is None:
            continue
        left, top, right, bottom = box
        regions.append((profile, image.crop(box), left, top))
    return regions


def region_box(profile: str, width: int, height: int) -> tuple[int, int, int, int] | None:
    normalized = profile.lower()
    if normalized == "full":
        return (0, 0, width, height)
    if normalized == "bottom_right":
        return (int(width * 0.50), int(height * 0.50), width, height)
    if normalized == "bottom_band":
        return (0, int(height * 0.65), width, height)
    if normalized == "right_band":
        return (int(width * 0.60), 0, width, height)
    return None


def preprocess_image(image: Image.Image, profile: str) -> tuple[Image.Image, float]:
    normalized = profile.lower()
    scale = 1.0
    processed = image.convert("RGB")
    if "scale3" in normalized:
        scale = 3.0
    elif "scale2" in normalized:
        scale = 2.0
    if scale != 1.0:
        processed = processed.resize((int(processed.width * scale), int(processed.height * scale)), Image.Resampling.LANCZOS)
    if "gray" in normalized or "binary" in normalized or "sharpen" in normalized:
        processed = processed.convert("L")
        processed = ImageEnhance.Contrast(processed).enhance(float(os.getenv("OCR_CONTRAST_FACTOR", "1.8")))
    if "binary" in normalized:
        threshold = int(os.getenv("OCR_BINARY_THRESHOLD", "180"))
        processed = processed.point(lambda value: 255 if value >= threshold else 0)
    if "sharpen" in normalized:
        processed = processed.filter(ImageFilter.SHARPEN)
    return processed.convert("RGB"), scale


def safe_profile_name(profile: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", profile) or "profile"


def scale_region_to_original_image(region: dict, scale: float, profile: str, offset_x: int = 0, offset_y: int = 0) -> dict:
    mapped = dict(region)
    xyxy = mapped.get("xyxy") or []
    if scale and scale != 1.0 and len(xyxy) == 4:
        scaled = [round(float(value) / scale, 4) for value in xyxy]
    elif len(xyxy) == 4:
        scaled = [float(value) for value in xyxy]
    else:
        scaled = []
    if len(scaled) == 4:
        mapped["xyxy"] = [
            round(scaled[0] + offset_x, 4),
            round(scaled[1] + offset_y, 4),
            round(scaled[2] + offset_x, 4),
            round(scaled[3] + offset_y, 4),
        ]
    mapped["profile"] = profile
    if offset_x or offset_y:
        mapped["cropOffset"] = {"x": offset_x, "y": offset_y}
    mapped["text"] = normalize_ocr_text(str(mapped.get("text") or ""))
    return mapped


def merge_ocr_regions(regions: list[dict]) -> list[dict]:
    by_key: dict[str, dict] = {}
    for region in regions:
        text = normalize_ocr_text(str(region.get("text") or ""))
        if not text:
            continue
        candidate = dict(region)
        candidate["text"] = text
        key = text
        previous = by_key.get(key)
        if previous is None or float(candidate.get("confidence") or 0) >= float(previous.get("confidence") or 0):
            by_key[key] = candidate
    return sorted(by_key.values(), key=lambda item: (box_top(item), box_left(item), str(item.get("text") or "")))


def box_left(region: dict) -> float:
    xyxy = region.get("xyxy") or [0]
    return float(xyxy[0]) if xyxy else 0.0


def box_top(region: dict) -> float:
    xyxy = region.get("xyxy") or [0, 0]
    return float(xyxy[1]) if len(xyxy) > 1 else 0.0


def normalize_ocr_text(text: str) -> str:
    value = text.strip()
    if not value:
        return ""
    replacements = {
        "：": ":",
        "－": "-",
        "–": "-",
        "—": "-",
        "　": " ",
    }
    for source, target in replacements.items():
        value = value.replace(source, target)
    value = re.sub(r"\s+", " ", value).strip().upper()
    value = re.sub(r"^:\s*", "", value)
    compact = value.replace(" ", "")
    compact = re.sub(r"^DRAW[1IT]NGN[0O]", "DRAWING NO", compact)
    compact = re.sub(r"^DRAWINGN[0O]", "DRAWING NO", compact)
    compact = re.sub(r"^DRAWINGNO", "DRAWING NO", compact)
    compact = re.sub(r"^DWGNO", "DRAWING NO", compact)
    compact = re.sub(r"^REVISION", "REV", compact)
    phrase = compact.replace("0", "O").replace("1", "I").replace(":", "")
    if phrase in {"REVRECORD", "REVISIONRECORD"} or (
        phrase.startswith("REV") and "SION" in phrase and "RECORD" in phrase
    ):
        return "REVISION RECORD"
    if compact.startswith("DRAWING NO"):
        suffix = compact[len("DRAWING NO") :]
        suffix = normalize_identifier_ocr_suffix(suffix)
        return "DRAWING NO" + suffix
    if compact.startswith("REV"):
        suffix = normalize_identifier_ocr_suffix(compact[len("REV") :])
        return "REV" + suffix
    if compact in {"TBD", "TODO", "XXX"}:
        return compact
    if compact in {"待定", "未定"}:
        return compact
    return normalize_identifier_ocr_suffix(value)


def normalize_identifier_ocr_suffix(value: str) -> str:
    value = value.replace("O", "0")
    value = re.sub(r"(?<=[A-Z])I(?=\d|$)", "1", value)
    value = re.sub(r"(?<=V)I$", "1", value)
    value = value.replace(" ", "")
    value = re.sub(r"([A-Z]+)(?=:|-|$)", lambda match: match.group(1).replace("0", "O"), value)
    if value and not value.startswith((":","-")) and re.match(r"^[A-Z0-9]", value):
        value = ": " + value
    value = value.replace(":", ": ")
    value = re.sub(r":\s+", ": ", value)
    return value


def run_tesseract(command: str, image_path: Path) -> str:
    timeout = int(os.getenv("OCR_TIMEOUT_SECONDS", "30"))
    psm = os.getenv("TESSERACT_PSM", "6")
    process = subprocess.run(
        [command, str(image_path), "stdout", "-l", ocr_language(), "--psm", psm, "tsv"],
        capture_output=True,
        check=False,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if process.returncode != 0:
        detail = (process.stderr or "").strip() or (process.stdout or "").strip() or f"exit code {process.returncode}"
        raise RuntimeError(f"Tesseract OCR failed: {detail}")
    return process.stdout or ""


def run_paddleocr(image_path: Path, min_confidence: float, language: str) -> list[dict]:
    from paddleocr import PaddleOCR

    kwargs = {"lang": language}
    try:
        ocr = PaddleOCR(
            **kwargs,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
    except ValueError:
        ocr = PaddleOCR(**kwargs, use_angle_cls=False, show_log=False)
    if hasattr(ocr, "predict"):
        result = ocr.predict(str(image_path))
    else:
        result = ocr.ocr(str(image_path), cls=False)
    return parse_paddleocr_result(result, min_confidence, language)


def parse_paddleocr_result(result: object, min_confidence: float, language: str) -> list[dict]:
    regions: list[dict] = []
    legacy_regions = parse_legacy_paddleocr_result(result, min_confidence, language)
    if legacy_regions:
        return legacy_regions
    pages = result if isinstance(result, list) else [result]
    for page in pages:
        data = normalize_paddle_page(page)
        texts = data.get("rec_texts") or data.get("texts") or []
        scores = data.get("rec_scores") or data.get("scores") or []
        boxes = data.get("rec_boxes") or data.get("dt_polys") or data.get("boxes") or []
        for index, text in enumerate(texts):
            value = str(text).strip()
            if not value:
                continue
            confidence = float(scores[index]) if index < len(scores) else 1.0
            if confidence < min_confidence:
                continue
            box = boxes[index] if index < len(boxes) else None
            xyxy = paddle_box_to_xyxy(box)
            if xyxy is None:
                continue
            regions.append(
                {
                    "text": value,
                    "confidence": round(max(0.0, min(confidence, 1.0)), 4),
                    "xyxy": xyxy,
                    "language": language,
                }
            )
    return regions


def parse_legacy_paddleocr_result(result: object, min_confidence: float, language: str) -> list[dict]:
    regions: list[dict] = []
    if not isinstance(result, list):
        return regions
    for page in result:
        if not isinstance(page, list):
            continue
        for item in page:
            if not isinstance(item, list) or len(item) < 2:
                continue
            box = item[0]
            text_score = item[1]
            if not isinstance(text_score, (tuple, list)) or len(text_score) < 2:
                continue
            text = str(text_score[0]).strip()
            if not text:
                continue
            confidence = float(text_score[1])
            if confidence < min_confidence:
                continue
            xyxy = paddle_box_to_xyxy(box)
            if xyxy is None:
                continue
            regions.append(
                {
                    "text": text,
                    "confidence": round(max(0.0, min(confidence, 1.0)), 4),
                    "xyxy": xyxy,
                    "language": language,
                }
            )
    return regions


def normalize_paddle_page(page: object) -> dict:
    if isinstance(page, dict):
        return page
    json_value = getattr(page, "json", None)
    if isinstance(json_value, dict):
        return json_value.get("res", json_value)
    if callable(json_value):
        value = json_value()
        if isinstance(value, dict):
            return value.get("res", value)
    return {}


def paddle_box_to_xyxy(box: object) -> list[float] | None:
    if box is None:
        return None
    if hasattr(box, "tolist"):
        box = box.tolist()
    if not isinstance(box, list):
        return None
    if len(box) == 4 and all(isinstance(value, (int, float)) for value in box):
        left, top, right, bottom = [float(value) for value in box]
        return [left, top, right, bottom]
    points = []
    for point in box:
        if hasattr(point, "tolist"):
            point = point.tolist()
        if isinstance(point, list) and len(point) >= 2:
            points.append((float(point[0]), float(point[1])))
    if not points:
        return None
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return [min(xs), min(ys), max(xs), max(ys)]


def parse_tesseract_tsv(output: str, min_confidence: float, language: str) -> list[dict]:
    regions: list[dict] = []
    reader = csv.DictReader(output.splitlines(), delimiter="\t")
    for row in reader:
        text = (row.get("text") or "").strip()
        if not text:
            continue
        try:
            confidence = float(row.get("conf") or -1)
        except ValueError:
            continue
        if confidence < 0:
            continue
        normalized_confidence = round(max(0.0, min(confidence / 100.0, 1.0)), 4)
        if normalized_confidence < min_confidence:
            continue
        try:
            left = float(row.get("left") or 0)
            top = float(row.get("top") or 0)
            width = float(row.get("width") or 0)
            height = float(row.get("height") or 0)
        except ValueError:
            continue
        regions.append(
            {
                "text": text,
                "confidence": normalized_confidence,
                "xyxy": [left, top, left + width, top + height],
                "language": language,
            }
        )
    return regions
