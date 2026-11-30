# LibreDWG Setup

DWG parsing is optional and depends on GNU LibreDWG command-line tools.

## How It Works

```text
DWG upload -> cad_worker -> dwg2dxf -> temporary DXF -> ezdxf parser -> backend review task
```

The backend and frontend do not parse DWG directly. They call CAD Worker through the same `/parse` interface used for DXF.

## Runtime Requirement

CAD Worker expects a `dwg2dxf` executable.

Options:

- Put `dwg2dxf` in PATH.
- Or set `LIBREDWG_DWG2DXF_BIN` to the executable path.
- For this workspace, the verified local tool is `.tools/libredwg-0.13.4/dwg2dxf.exe` after extracting the official `libredwg-0.13.4-win64.zip` release.

Example:

```powershell
$env:LIBREDWG_DWG2DXF_BIN=(Resolve-Path .tools\libredwg-0.13.4\dwg2dxf.exe).Path
.\.venv\Scripts\python.exe -m uvicorn cad_worker.app.main:app --host 127.0.0.1 --port 9000
```

The adapter intentionally performs a full `dwg2dxf` conversion. It does not use `--minimal`, because minimal conversion can drop block definitions that are still referenced by `INSERT` entities and then break downstream rendering or evidence extraction.

## Expected Behavior

- If LibreDWG is installed and conversion succeeds, DWG files follow the same parser and rule pipeline as DXF.
- If LibreDWG is missing, the review task fails with a clear error message.
- If a DWG version is unsupported by LibreDWG, the task fails and can be retried after conversion tooling is updated.
- Some public LibreDWG regression files contain disabled/off layers. They are valid for decode, conversion and structured parsing, but they should not be used alone to claim non-blank visual preview coverage.

## Testing

Unit tests cover the missing-tool path and the full-conversion structure contract. Public DWG candidates are tracked as remote-cache-only metadata:

```powershell
.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py --manifest-only
.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py
```

The manifest currently uses official LibreDWG test data pinned by commit and SHA-256. These files stay out of the repository and are downloaded into `.run/external-dwg-candidates/` only during local validation.
