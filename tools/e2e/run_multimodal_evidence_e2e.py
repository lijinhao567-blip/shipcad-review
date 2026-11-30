from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import httpx


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DXF = ROOT / "datasets" / "rules" / "cases" / "missing_title_block.dxf"
REQUIRED_RULES = {"OCR_PLACEHOLDER_TEXT", "YOLO_TITLE_BLOCK_CAD_MISSING"}


@dataclass
class MockWorker:
    name: str
    server: ThreadingHTTPServer
    thread: threading.Thread

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def consume_http_request_body(handler: BaseHTTPRequestHandler) -> None:
    transfer_encoding = (handler.headers.get("Transfer-Encoding") or "").lower()
    if "chunked" in transfer_encoding:
        while True:
            size_line = handler.rfile.readline()
            if not size_line:
                return
            size_text = size_line.split(b";", 1)[0].strip()
            if not size_text:
                continue
            chunk_size = int(size_text, 16)
            if chunk_size == 0:
                while True:
                    trailer_line = handler.rfile.readline()
                    if trailer_line in {b"", b"\r\n", b"\n"}:
                        return
            handler.rfile.read(chunk_size)
            handler.rfile.read(2)
    else:
        length = int(handler.headers.get("Content-Length") or 0)
        if length:
            handler.rfile.read(length)


class MockVisionHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.startswith("/health"):
            self.write_json({"status": "ok"})
            return
        if self.path.startswith("/capabilities"):
            self.write_json({"engine": "mock-yolov8", "modelConfigured": True})
            return
        self.send_error(404)

    def do_POST(self) -> None:
        self.consume_body()
        if not self.path.startswith("/detect"):
            self.send_error(404)
            return
        self.write_json(
            {
                "detections": [
                    {
                        "classId": 1,
                        "className": "title_block",
                        "confidence": 0.93,
                        "xyxy": [120.0, 80.0, 460.0, 220.0],
                    }
                ],
                "imageWidth": 640,
                "imageHeight": 480,
                "engine": "mock-yolov8",
            }
        )

    def log_message(self, format: str, *args: object) -> None:
        return

    def consume_body(self) -> None:
        consume_http_request_body(self)

    def write_json(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True


class MockOcrHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path.startswith("/health"):
            self.write_json({"status": "ok"})
            return
        if self.path.startswith("/capabilities"):
            self.write_json({"engine": "mock-ocr", "commandAvailable": True, "language": "eng"})
            return
        self.send_error(404)

    def do_POST(self) -> None:
        self.consume_body()
        if not self.path.startswith("/ocr"):
            self.send_error(404)
            return
        self.write_json(
            {
                "regions": [
                    {
                        "text": "TBD bracket detail",
                        "confidence": 0.91,
                        "xyxy": [24.0, 32.0, 260.0, 68.0],
                        "language": "eng",
                    }
                ],
                "imageWidth": 640,
                "imageHeight": 480,
                "engine": "mock-ocr",
                "language": "eng",
            }
        )

    def log_message(self, format: str, *args: object) -> None:
        return

    def consume_body(self) -> None:
        consume_http_request_body(self)

    def write_json(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True


class MultimodalEvidenceE2E:
    def __init__(self, base_url: str, username: str, password: str, poll_seconds: int) -> None:
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.poll_seconds = poll_seconds
        self.client = httpx.Client(base_url=self.base_url, timeout=30.0)
        self.headers: dict[str, str] = {}

    def close(self) -> None:
        self.client.close()

    def request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        headers = dict(self.headers)
        headers.update(kwargs.pop("headers", {}))
        response = self.client.request(method, path, headers=headers, **kwargs)
        if response.status_code >= 400:
            try:
                detail = response.json()
            except ValueError:
                detail = response.text
            raise RuntimeError(f"{method} {path} failed with {response.status_code}: {detail}")
        return response

    def login(self) -> None:
        response = self.request("POST", "/api/auth/login", json={"username": self.username, "password": self.password})
        self.headers = {"Authorization": f"Bearer {response.json()['token']}"}

    def assert_required_rules(self) -> None:
        rules = self.request("GET", "/api/rules").json()
        enabled = {rule.get("code") for rule in rules if rule.get("enabled")}
        missing = sorted(REQUIRED_RULES - enabled)
        if missing:
            raise AssertionError(
                f"backend is missing enabled rules {missing}; restart Spring Boot so DataInitializer can seed them"
            )

    def create_project(self) -> dict[str, Any]:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        return self.request(
            "POST",
            "/api/projects",
            json={
                "name": f"Multimodal Evidence E2E {stamp}",
                "shipNo": f"EVIDENCE-{stamp}",
                "owner": "Automated Acceptance",
                "description": "Generated by tools/e2e/run_multimodal_evidence_e2e.py",
            },
        ).json()

    def create_drawing(self, project_id: str) -> dict[str, Any]:
        return self.request(
            "POST",
            "/api/drawings",
            json={
                "projectId": project_id,
                "drawingNo": "EVIDENCE-CROSS-CHECK-001",
                "title": "Evidence Cross Check Section",
                "discipline": "Hull Structure",
            },
        ).json()

    def upload_version(self, drawing_id: str, dxf_path: Path) -> dict[str, Any]:
        with dxf_path.open("rb") as file:
            response = self.request(
                "POST",
                "/api/versions/upload",
                data={"drawingId": drawing_id, "versionNo": "V1"},
                files={"file": (dxf_path.name, file, "application/dxf")},
            )
        return response.json()

    def rendered_image_check(self, version_id: str) -> None:
        response = self.request("GET", f"/api/versions/{version_id}/rendered-image")
        if not response.content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise AssertionError("rendered-image endpoint did not return PNG content")

    def create_review_task(self, version_id: str) -> dict[str, Any]:
        return self.request(
            "POST",
            "/api/review-tasks",
            json={
                "versionId": version_id,
                "autoVision": True,
                "autoOcr": True,
                "forceRender": False,
                "visionConfidence": 0.25,
                "ocrConfidence": 0.5,
            },
        ).json()

    def wait_for_task(self, task_id: str) -> dict[str, Any]:
        deadline = time.time() + self.poll_seconds
        last_task: dict[str, Any] | None = None
        while time.time() < deadline:
            task = self.request("GET", f"/api/review-tasks/{task_id}").json()
            last_task = task
            if task["status"] in {"FINISHED", "FAILED"}:
                return task
            time.sleep(1.0)
        raise TimeoutError(f"Review task {task_id} did not finish in {self.poll_seconds}s. Last task={last_task}")

    def task_steps(self, task_id: str) -> list[dict[str, Any]]:
        return self.request("GET", f"/api/review-tasks/{task_id}/steps").json()

    def issues(self, task_id: str) -> list[dict[str, Any]]:
        return self.request("GET", "/api/issues", params={"taskId": task_id}).json()

    def version_evidence(self, version_id: str, evidence_type: str) -> list[dict[str, Any]]:
        return self.request("GET", f"/api/versions/{version_id}/evidences", params={"type": evidence_type}).json()

    def create_report(self, task_id: str) -> dict[str, Any]:
        return self.request("POST", "/api/reports", json={"taskId": task_id}).json()

    def report_download_check(self, report_id: str) -> None:
        response = self.request("GET", f"/api/reports/{report_id}/download")
        if len(response.content) == 0:
            raise AssertionError("report download endpoint returned an empty body")
        if "text/markdown" not in response.headers.get("content-type", ""):
            raise AssertionError(f"report download returned unexpected content type: {response.headers.get('content-type')}")
        if "attachment" not in response.headers.get("content-disposition", ""):
            raise AssertionError("report download is missing attachment content disposition")

    def run(self, dxf_path: Path) -> dict[str, Any]:
        self.login()
        self.assert_required_rules()
        project = self.create_project()
        drawing = self.create_drawing(project["id"])
        version = self.upload_version(drawing["id"], dxf_path)

        task = self.create_review_task(version["id"])
        finished = self.wait_for_task(task["id"])
        if finished["status"] != "FINISHED":
            raise AssertionError(f"review task failed: {finished.get('errorMessage')}")
        self.assert_task_steps(
            task["id"],
            {
                "PARSE": "SUCCESS",
                "RENDER": "SUCCESS",
                "VISION": "SUCCESS",
                "OCR": "SUCCESS",
                "RULES": "SUCCESS",
            },
        )

        self.rendered_image_check(version["id"])
        yolo_version_evidence = self.task_evidence(version["id"], "YOLO_SYMBOL", task["id"])
        ocr_version_evidence = self.task_evidence(version["id"], "OCR_TEXT", task["id"])
        if not yolo_version_evidence:
            raise AssertionError("auto review did not create task-scoped YOLO_SYMBOL evidence")
        if not ocr_version_evidence:
            raise AssertionError("auto review did not create task-scoped OCR_TEXT evidence")
        self.assert_visual_location(yolo_version_evidence[0], "YOLO_SYMBOL")
        self.assert_visual_location(ocr_version_evidence[0], "OCR_TEXT")

        issues = self.issues(task["id"])
        self.assert_issue_chain(issues, "YOLO_TITLE_BLOCK_CAD_MISSING", "YOLO_SYMBOL", yolo_version_evidence[0])
        self.assert_issue_chain(issues, "OCR_PLACEHOLDER_TEXT", "OCR_TEXT", ocr_version_evidence[0])
        report = self.create_report(task["id"])
        self.assert_report(report)
        self.report_download_check(report["id"])

        return {
            "projectId": project["id"],
            "drawingId": drawing["id"],
            "versionId": version["id"],
            "taskId": task["id"],
            "issueRules": sorted({issue["ruleCode"] for issue in issues}),
            "reportId": report["id"],
            "coordinateContract": "CAD_MODEL <-> RASTER_IMAGE verified",
        }

    def task_evidence(self, version_id: str, evidence_type: str, task_id: str) -> list[dict[str, Any]]:
        return [
            evidence
            for evidence in self.version_evidence(version_id, evidence_type)
            if evidence.get("taskId") == task_id
        ]

    def assert_issue_chain(
        self,
        issues: list[dict[str, Any]],
        rule_code: str,
        expected_evidence_type: str,
        source_evidence: dict[str, Any],
    ) -> None:
        source_evidence_id = source_evidence["id"]
        matches = [issue for issue in issues if issue.get("ruleCode") == rule_code]
        if not matches:
            actual = sorted({issue.get("ruleCode") for issue in issues})
            raise AssertionError(f"missing issue for {rule_code}; actual rules={actual}")
        issue = matches[0]
        evidence_items = issue.get("evidences") or []
        evidence_types = {item.get("evidenceType") for item in evidence_items}
        required = {"RULE_RESULT", "KNOWLEDGE_CLAUSE", expected_evidence_type}
        missing = sorted(required - evidence_types)
        if missing:
            raise AssertionError(f"{rule_code} missing evidence types {missing}; evidenceTypes={sorted(evidence_types)}")
        explanation = issue.get("aiExplanation") or {}
        if not explanation.get("summary") or not explanation.get("basis"):
            raise AssertionError(f"{rule_code} is missing AI explanation derived from evidence")
        source_refs = [
            item
            for item in evidence_items
            if item.get("evidenceType") == expected_evidence_type
            and source_evidence_id in (item.get("payloadJson") or "")
        ]
        if not source_refs:
            raise AssertionError(f"{rule_code} did not cite sourceEvidenceId={source_evidence_id}")
        if source_refs[0].get("location") != source_evidence.get("location"):
            raise AssertionError(f"{rule_code} did not preserve the source evidence location contract")

    def assert_visual_location(self, evidence: dict[str, Any], evidence_type: str) -> None:
        location = evidence.get("location") or {}
        bounds = location.get("bounds") or {}
        transform = location.get("transform") or {}
        source_bounds = transform.get("sourceBounds") or {}
        target_bounds = transform.get("targetBounds") or {}
        if location.get("coordinateSpace") != "RASTER_IMAGE":
            raise AssertionError(f"{evidence_type} location is not in RASTER_IMAGE space: {location}")
        if location.get("referenceType") != "BOUNDING_BOX":
            raise AssertionError(f"{evidence_type} location is not a bounding box: {location}")
        if not self.valid_bounds(bounds):
            raise AssertionError(f"{evidence_type} location has invalid pixel bounds: {bounds}")
        if not isinstance(location.get("imageWidth"), int) or location["imageWidth"] <= 0:
            raise AssertionError(f"{evidence_type} location has invalid imageWidth: {location.get('imageWidth')}")
        if not isinstance(location.get("imageHeight"), int) or location["imageHeight"] <= 0:
            raise AssertionError(f"{evidence_type} location has invalid imageHeight: {location.get('imageHeight')}")
        if transform.get("sourceSpace") != "RASTER_IMAGE" or transform.get("targetSpace") != "CAD_MODEL":
            raise AssertionError(f"{evidence_type} location has invalid raster-to-CAD transform: {transform}")
        if not self.valid_bounds(source_bounds) or not self.valid_bounds(target_bounds):
            raise AssertionError(f"{evidence_type} transform bounds are invalid: {transform}")

    @staticmethod
    def valid_bounds(bounds: dict[str, Any]) -> bool:
        values = [bounds.get(key) for key in ("minX", "minY", "maxX", "maxY")]
        return (
            all(isinstance(value, (int, float)) for value in values)
            and values[0] <= values[2]
            and values[1] <= values[3]
        )

    def assert_report(self, report: dict[str, Any]) -> None:
        content = report.get("content") or ""
        for rule_code in REQUIRED_RULES:
            if rule_code not in content:
                raise AssertionError(f"report is missing rule {rule_code}")
        if "YOLO_SYMBOL" not in content or "OCR_TEXT" not in content:
            raise AssertionError("report is missing multimodal evidence types")
        if "AI" not in content:
            raise AssertionError("report is missing AI explanation section")

    def assert_task_steps(self, task_id: str, expected: dict[str, str]) -> None:
        steps = self.task_steps(task_id)
        by_code = {step.get("stepCode"): step for step in steps}
        missing = sorted(set(expected) - set(by_code))
        if missing:
            raise AssertionError(f"review task {task_id} is missing steps {missing}; actual={sorted(by_code)}")
        mismatches = {
            code: {"expected": status, "actual": by_code[code].get("status")}
            for code, status in expected.items()
            if by_code[code].get("status") != status
        }
        if mismatches:
            raise AssertionError(f"review task {task_id} step status mismatch: {mismatches}")


def make_mock_worker(name: str, host: str, port: int, handler: type[BaseHTTPRequestHandler]) -> MockWorker:
    server = ThreadingHTTPServer((host, port), handler)
    thread = threading.Thread(target=server.serve_forever, name=name, daemon=True)
    return MockWorker(name, server, thread)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Run an end-to-end check for rendered CAD images, YOLO/OCR version evidence, and review rule consumption. "
            "The backend and CAD worker must already be running."
        )
    )
    parser.add_argument("--base-url", default="http://127.0.0.1:8080", help="Spring Boot API base URL")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", default="admin123")
    parser.add_argument("--dxf", type=Path, default=DEFAULT_DXF, help="DXF file with missing CAD title block")
    parser.add_argument("--poll-seconds", type=int, default=45)
    parser.add_argument("--mock-host", default="127.0.0.1")
    parser.add_argument("--vision-port", type=int, default=9100)
    parser.add_argument("--ocr-port", type=int, default=9200)
    parser.add_argument(
        "--no-mock-workers",
        action="store_true",
        help="Do not start deterministic mock workers; use the backend's configured workers instead.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    dxf_path = args.dxf.resolve()
    if not dxf_path.exists():
        print(f"DXF fixture not found: {dxf_path}", file=sys.stderr)
        return 2

    workers: list[MockWorker] = []
    if not args.no_mock_workers:
        try:
            workers = [
                make_mock_worker("mock-vision-worker", args.mock_host, args.vision_port, MockVisionHandler),
                make_mock_worker("mock-ocr-worker", args.mock_host, args.ocr_port, MockOcrHandler),
            ]
            for worker in workers:
                worker.start()
        except OSError as exc:
            print(
                "Failed to start mock workers. Stop existing services on the mock ports, "
                "rerun with --vision-port/--ocr-port and matching SHIPCAD_VISION_URL/SHIPCAD_OCR_URL, "
                "or rerun with --no-mock-workers if the backend already points to real workers. "
                f"Detail: {exc}",
                file=sys.stderr,
            )
            return 2

    runner = MultimodalEvidenceE2E(args.base_url, args.username, args.password, args.poll_seconds)
    try:
        result = runner.run(dxf_path)
    except Exception as exc:
        print(f"Multimodal evidence E2E failed: {exc}", file=sys.stderr)
        return 1
    finally:
        runner.close()
        for worker in workers:
            worker.stop()

    print("\nMultimodal evidence E2E passed")
    print("-" * 88)
    for key, value in result.items():
        print(f"{key}: {value}")
    print("-" * 88)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
