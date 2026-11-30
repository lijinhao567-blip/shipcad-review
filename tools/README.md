# Engineering tools

Run commands from the repository root. Python CLIs support direct invocation
(`python tools/<group>/<script>.py`); imported modules use `tools.<group>.<module>`.
The existing `dataset_factory/`, `vision_dataset/`, and `vision_training/` directories
remain shared implementation libraries, and `tests/` remains the regression suite.

| Directory | Purpose |
| --- | --- |
| `checks/` | Repository, security, CAD dataset and release acceptance checks |
| `e2e/` | Live API regressions, demonstration and browser smoke scripts |
| `datasets/` | Deterministic generators, validators and public candidate preparation |
| `vision/` | Annotation tasks, model training, evaluation and diagnostics |
| `environment/` | Python environment verification and download audit helpers |

## Relocated entry points

Update local commands to the paths below. No compatibility launchers are retained.
The legacy `tools/generate_complex_dxf_dataset.py` and
`tools/generate_dataset_factory.py` values in `generatedBy` and generator allowlists
remain stable provenance identifiers; they are not executable command paths.
Existing dataset artifacts and their hashes are unchanged by this reorganization.

| Previous path | Current path |
| --- | --- |
| `tools/build_public_vision_test.py` | `tools/datasets/build_public_vision_test.py` |
| `tools/check_action_pins.py` | `tools/checks/check_action_pins.py` |
| `tools/check_complex_dxf_dataset.py` | `tools/checks/check_complex_dxf_dataset.py` |
| `tools/check_deployment_security.py` | `tools/checks/check_deployment_security.py` |
| `tools/check_dxf_viewer_dataset.mjs` | `tools/checks/check_dxf_viewer_dataset.mjs` |
| `tools/check_external_dwg_candidates.py` | `tools/checks/check_external_dwg_candidates.py` |
| `tools/check_external_dxf_candidates.py` | `tools/checks/check_external_dxf_candidates.py` |
| `tools/check_external_dxf_viewer_candidates.mjs` | `tools/checks/check_external_dxf_viewer_candidates.mjs` |
| `tools/check_mvp_acceptance.py` | `tools/checks/check_mvp_acceptance.py` |
| `tools/check_python_requirements.py` | `tools/checks/check_python_requirements.py` |
| `tools/check_release_readiness.py` | `tools/checks/check_release_readiness.py` |
| `tools/check_rule_golden_coverage.py` | `tools/checks/check_rule_golden_coverage.py` |
| `tools/create_vision_annotation_task.py` | `tools/vision/create_vision_annotation_task.py` |
| `tools/diagnose_public_vision_candidates.py` | `tools/vision/diagnose_public_vision_candidates.py` |
| `tools/download_log.py` | `tools/environment/download_log.py` |
| `tools/evaluate_vision_baseline.py` | `tools/vision/evaluate_vision_baseline.py` |
| `tools/export_public_vision_negatives.py` | `tools/datasets/export_public_vision_negatives.py` |
| `tools/generate_complex_dxf_dataset.py` | `tools/datasets/generate_complex_dxf_dataset.py` |
| `tools/generate_dataset_factory.py` | `tools/datasets/generate_dataset_factory.py` |
| `tools/generate_golden_dataset.py` | `tools/datasets/generate_golden_dataset.py` |
| `tools/generate_vision_dataset.py` | `tools/datasets/generate_vision_dataset.py` |
| `tools/prepare_public_vision_candidates.py` | `tools/datasets/prepare_public_vision_candidates.py` |
| `tools/record_python_environment_downloads.py` | `tools/environment/record_python_environment_downloads.py` |
| `tools/run_access_control_e2e.py` | `tools/e2e/run_access_control_e2e.py` |
| `tools/run_dataset_factory_e2e.py` | `tools/e2e/run_dataset_factory_e2e.py` |
| `tools/run_demo_walkthrough.py` | `tools/e2e/run_demo_walkthrough.py` |
| `tools/run_dxf_viewer_issue_focus_smoke.mjs` | `tools/e2e/run_dxf_viewer_issue_focus_smoke.mjs` |
| `tools/run_dxf_viewer_webgl_smoke.mjs` | `tools/e2e/run_dxf_viewer_webgl_smoke.mjs` |
| `tools/run_golden_e2e.py` | `tools/e2e/run_golden_e2e.py` |
| `tools/run_multimodal_evidence_e2e.py` | `tools/e2e/run_multimodal_evidence_e2e.py` |
| `tools/run_ocr_quality_e2e.py` | `tools/e2e/run_ocr_quality_e2e.py` |
| `tools/run_real_multimodal_worker_e2e.py` | `tools/e2e/run_real_multimodal_worker_e2e.py` |
| `tools/run_secret_scan.py` | `tools/checks/run_secret_scan.py` |
| `tools/run_task_retry_e2e.py` | `tools/e2e/run_task_retry_e2e.py` |
| `tools/summarize_vision_evaluation.py` | `tools/vision/summarize_vision_evaluation.py` |
| `tools/train_vision_baseline.py` | `tools/vision/train_vision_baseline.py` |
| `tools/validate_dataset_factory.py` | `tools/datasets/validate_dataset_factory.py` |
| `tools/validate_public_vision_candidates.py` | `tools/datasets/validate_public_vision_candidates.py` |
| `tools/validate_public_vision_test.py` | `tools/datasets/validate_public_vision_test.py` |
| `tools/validate_vision_dataset.py` | `tools/datasets/validate_vision_dataset.py` |
| `tools/verify_python_environment.py` | `tools/environment/verify_python_environment.py` |
