# Complex Review Scenarios Design

## Goal

Promote the repository's synthetic ship-oriented DXF fixtures from parser and preview inputs into full review workflow scenarios. The new gate must exercise upload, structured parsing, deterministic rules, evidence persistence, report generation, and file download on drawings with many entities and repeated symbols.

## Scope

The first scenario set uses only the three self-created fixtures in `datasets/parser/cases/`:

- `complex_ship_section.dxf`
- `dense_deck_grid.dxf`
- `bulkhead_penetration_plan.dxf`

External DXF and DWG candidates remain compatibility inputs. They must not receive compliance labels without a reviewed annotation process.

## Dataset Boundary

Create `datasets/scenarios/expected.json`. Each case references a parser fixture through a relative path and records:

- drawing metadata and uploaded version;
- exact expected rule codes and issue count;
- parser expectations appropriate to the scenario;
- evidence expectations for rules that identify a CAD entity.

This manifest is intentionally separate from `datasets/rules/expected.json`. The rule golden dataset proves isolated rule behavior and positive/negative coverage. The scenario dataset proves combined behavior and guards against false positives on more complex drawings.

## Execution

Add `deploy/run-complex-review-e2e.ps1`. It checks backend and CAD Worker health, then invokes the existing `tools/run_golden_e2e.py` with the scenario manifest. Reusing the existing runner keeps authentication, upload, task polling, evidence checks, report checks, and file download checks identical to the rule golden path.

The complete MVP acceptance runner executes this scenario gate after the isolated rule golden E2E and before the business walkthrough. A failure stops the acceptance run and is recorded as a named step.

## Truth And Maintenance

Scenario expectations are derived from self-created fixture intent plus observed deterministic rule behavior. They are not classification-society claims.

When a parser fixture changes, both `datasets/parser/manifest.json` and `datasets/scenarios/expected.json` must be reviewed. A rule change must update scenario expectations only when the changed result is intentional and explained in documentation.

## Acceptance

- All three scenarios finish through the real backend and CAD Worker.
- The actual rule set exactly matches each declared expectation.
- Parser counts, layers, blocks, and entity types satisfy the scenario contract.
- Issues retain valid CAD entity references and evidence.
- Reports and uploaded files remain downloadable.
- The full MVP acceptance runner includes and passes the complex scenario step.

