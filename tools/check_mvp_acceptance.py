from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class Check:
    name: str
    status: str
    detail: str


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def fail(name: str, detail: str) -> Check:
    return Check(name, "FAIL", detail)


def pass_check(name: str, detail: str) -> Check:
    return Check(name, "PASS", detail)


def check_release_preflight(run_dir: Path) -> Check:
    path = run_dir / "release-preflight.json"
    if not path.is_file():
        return fail("release preflight", f"missing {path}")
    payload = load_json(path)
    failed = [item for item in payload.get("checks", []) if item.get("status") == "FAIL"]
    if not payload.get("ready") or failed:
        names = ", ".join(str(item.get("name", "unknown")) for item in failed) or "ready=false"
        return fail("release preflight", f"preflight not ready: {names}")
    warnings = [item for item in payload.get("checks", []) if item.get("status") == "WARN"]
    detail = f"{len(payload.get('checks', []))} checks, {len(warnings)} warnings"
    return pass_check("release preflight", detail)


def check_demo_walkthrough(run_dir: Path) -> Check:
    candidates = sorted(run_dir.glob("demo-walkthrough-*.md"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not candidates:
        return fail("demo walkthrough", "missing demo walkthrough markdown artifact")
    path = candidates[0]
    content = path.read_text(encoding="utf-8")
    if "# ShipCAD Demo Walkthrough" not in content or "## Acceptance Checks" not in content:
        return fail("demo walkthrough", f"{path} is not a valid walkthrough summary")
    if "| FAIL |" in content or "FAIL |" in content:
        return fail("demo walkthrough", f"{path} contains failed acceptance checks")
    return pass_check("demo walkthrough", path.name)


def check_smoke(run_dir: Path, name: str, json_name: str) -> Check:
    path = run_dir / json_name
    if not path.is_file():
        return fail(name, f"missing {path}")
    payload = load_json(path)
    failed_assertions = [
        assertion_name for assertion_name, ok in (payload.get("assertions") or {}).items() if ok is not True
    ]
    if payload.get("ok") is not True or failed_assertions:
        detail = ", ".join(failed_assertions) or "ok=false"
        return fail(name, f"smoke assertions failed: {detail}")

    screenshot_value = (payload.get("artifacts") or {}).get("screenshot")
    if not screenshot_value:
        return fail(name, "smoke report does not declare screenshot artifact")
    screenshot = Path(screenshot_value)
    if not screenshot.is_absolute():
        screenshot = run_dir.parent / screenshot
    if not screenshot.is_file() or screenshot.stat().st_size == 0:
        return fail(name, f"missing or empty screenshot artifact: {screenshot}")
    return pass_check(name, f"{path.name}, screenshot={screenshot.name}")


def check_acceptance(repo: Path) -> list[Check]:
    run_dir = repo / ".run"
    return [
        check_release_preflight(run_dir),
        check_demo_walkthrough(run_dir),
        check_smoke(run_dir, "dxf-viewer WebGL smoke", "dxf-viewer-webgl-smoke.json"),
        check_smoke(run_dir, "dxf-viewer issue focus smoke", "dxf-viewer-issue-focus-smoke.json"),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description="Check local MVP acceptance artifacts after running demo/smoke scripts.")
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()

    repo = args.repo.resolve()
    checks = check_acceptance(repo)
    for check in checks:
        print(f"[{check.status}] {check.name}: {check.detail}")
    return 0 if all(check.status != "FAIL" for check in checks) else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"MVP acceptance check failed: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
