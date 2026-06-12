# Complex Review Scenarios

`expected.json` promotes the synthetic ship-oriented fixtures in `datasets/parser/cases/` into full review workflow regressions.

These scenarios validate combined behavior on drawings with repeated frames, weld symbols, dimensions, hatches, penetrations, reinforcement and section marks. Three clean scenarios guard against false positives; one complex multi-defect scenario requires five independently located findings in the same review task. They use the same live upload, parsing, rule, evidence, report and download path as the isolated rule golden dataset.

The scenarios are self-created engineering fixtures, not classification-society reference drawings. Their expected results only describe the repository's deterministic MVP rules. External DXF and DWG candidates are excluded because compatibility samples must not receive compliance labels without reviewed annotations.

Run against an existing backend and CAD Worker:

```powershell
.\deploy\run-complex-review-e2e.ps1
```
