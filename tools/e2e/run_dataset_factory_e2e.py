from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.e2e.run_demo_walkthrough import DemoWalkthrough
from tools.datasets.validate_dataset_factory import validate_manifest


DEFAULT_MANIFEST = ROOT / "datasets" / "factory" / "manifest.json"
DEFAULT_OUTPUT_DIR = ROOT / ".run" / "dataset-factory-e2e"


def validate_version_outcome(outcome: dict[str, Any], issues: list[dict[str, Any]]) -> list[str]:
    expected = sorted(str(code) for code in outcome["expectedRuleCodes"])
    actual = sorted(str(issue.get("ruleCode") or "") for issue in issues)
    errors: list[str] = []
    if actual != expected:
        errors.append(f"{outcome['versionNo']}: unexpected rule codes expected={expected} actual={actual}")
    if len(issues) != int(outcome["expectedIssueCount"]):
        errors.append(
            f"{outcome['versionNo']}: issue count expected={outcome['expectedIssueCount']} actual={len(issues)}"
        )
    for issue in issues:
        evidence_types = {item.get("evidenceType") for item in issue.get("evidences") or []}
        if "RULE_RESULT" not in evidence_types:
            errors.append(f"{outcome['versionNo']}: issue {issue.get('id')} lacks RULE_RESULT evidence")
    return errors


def parse_json(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if not isinstance(value, str) or not value.strip():
        return {}
    try:
        payload = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def run_factory_e2e(
    base_url: str,
    username: str,
    password: str,
    poll_seconds: int,
    manifest_path: Path,
) -> dict[str, Any]:
    validation_errors = validate_manifest(manifest_path, render=False)
    if validation_errors:
        raise AssertionError("\n".join(validation_errors))

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    samples = sorted(manifest["samples"], key=lambda sample: sample["versionNo"])
    runner = DemoWalkthrough(base_url, username, password, poll_seconds)
    try:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        runner.login()
        project = runner.create_project(stamp)
        drawing = runner.create_drawing(project["id"], stamp)
        versions: list[dict[str, Any]] = []
        tasks: list[dict[str, Any]] = []
        issues_by_version: dict[str, list[dict[str, Any]]] = {}
        steps_by_version: dict[str, list[dict[str, Any]]] = {}
        errors: list[str] = []

        for sample in samples:
            version_no = str(sample["versionNo"])
            file_path = (manifest_path.parent / sample["file"]).resolve()
            version = runner.upload_version(drawing["id"], version_no, file_path)
            if runner.file_size(version["id"]) <= 0:
                errors.append(f"{version_no}: file endpoint returned no content")
            task = runner.create_review_task(version["id"])
            finished = runner.wait_for_task(task["id"])
            if finished.get("status") != "FINISHED":
                errors.append(f"{version_no}: review task status={finished.get('status')}")
            issues = runner.issues(task["id"])
            steps = runner.task_steps(task["id"])
            errors.extend(validate_version_outcome(sample, issues))
            versions.append(version)
            tasks.append(finished)
            issues_by_version[version_no] = issues
            steps_by_version[version_no] = steps

        v2_rule_step = next(
            step for step in steps_by_version["V2"] if step.get("stepCode") == "RULES"
        )
        v2_detail = parse_json(v2_rule_step.get("detailJson"))
        if v2_detail.get("previousVersionId") != versions[0]["id"]:
            errors.append("V2: RULES step did not reference the uploaded V1 as previousVersionId")

        comparison = runner.compare_versions(versions[0]["id"], versions[1]["id"])
        circle_delta = next(
            (
                item.get("delta")
                for item in comparison.get("typeDeltas") or []
                if item.get("name") == "CIRCLE"
            ),
            None,
        )
        if circle_delta != 2:
            errors.append(f"version compare: expected CIRCLE delta=2 actual={circle_delta}")
        if int(comparison.get("entityCountDelta") or 0) <= 0:
            errors.append("version compare: expected a positive entityCountDelta")
        if errors:
            raise AssertionError("\n".join(errors))

        return {
            "project": project,
            "drawing": drawing,
            "versions": versions,
            "tasks": tasks,
            "issuesByVersion": issues_by_version,
            "stepsByVersion": steps_by_version,
            "comparison": comparison,
            "manifest": str(manifest_path),
        }
    finally:
        runner.close()


def write_outputs(output_dir: Path, result: dict[str, Any]) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    json_path = output_dir / f"dataset-factory-e2e-{stamp}.json"
    markdown_path = output_dir / f"dataset-factory-e2e-{stamp}.md"
    json_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    versions = result["versions"]
    tasks = result["tasks"]
    issues_by_version = result["issuesByVersion"]
    comparison = result["comparison"]
    v2_detail = parse_json(next(
        step for step in result["stepsByVersion"]["V2"] if step.get("stepCode") == "RULES"
    ).get("detailJson"))
    circle_delta = next(
        (
            item.get("delta")
            for item in comparison.get("typeDeltas") or []
            if item.get("name") == "CIRCLE"
        ),
        "",
    )
    lines = [
        "# Dataset Factory E2E",
        "",
        "| Version | Version ID | Task ID | Rule Codes |",
        "| --- | --- | --- | --- |",
    ]
    for version, task in zip(versions, tasks, strict=True):
        version_no = version["versionNo"]
        codes = ", ".join(issue.get("ruleCode", "") for issue in issues_by_version[version_no])
        lines.append(f"| {version_no} | {version['id']} | {task['id']} | {codes} |")
    lines.extend([
        "",
        f"- Previous version ID in V2 RULES step: `{v2_detail.get('previousVersionId', '')}`",
        f"- Entity delta: `{comparison.get('entityCountDelta')}`",
        f"- CIRCLE delta: `{circle_delta}`",
    ])
    markdown_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, markdown_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the generated V1/V2 dataset-factory review flow.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", default="admin123")
    parser.add_argument("--poll-seconds", type=int, default=90)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    result = run_factory_e2e(
        args.base_url,
        args.username,
        args.password,
        args.poll_seconds,
        args.manifest.resolve(),
    )
    json_path, markdown_path = write_outputs(args.output_dir.resolve(), result)
    print(f"Dataset factory E2E passed: {json_path}")
    print(f"Dataset factory E2E report: {markdown_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
