# External CAD Candidates

This directory stores metadata only. Third-party DXF/DWG files are not committed to the repository.

`manifest.json` pins every candidate to a specific source commit and records:

- source repository, path, and immutable download URL
- license and attribution
- SHA-256 and expected file size
- CAD Worker parser/render expectations
- `dxf-viewer` parser expectations

Validation downloads files into the ignored `.run/external-dxf-candidates/` directory:

```powershell
.\.venv\Scripts\python.exe tools\checks\check_external_dxf_candidates.py
node tools\checks\check_external_dxf_viewer_candidates.mjs
```

To validate only the tracked manifest without network access:

```powershell
.\.venv\Scripts\python.exe tools\checks\check_external_dxf_candidates.py --manifest-only
```

`dwg_manifest.json` records official LibreDWG DWG regression files pinned to a specific LibreDWG commit. They validate DWG decode, `dwg2dxf` conversion, and structured parsing:

```powershell
.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py --manifest-only
.\.venv\Scripts\python.exe tools\checks\check_external_dwg_candidates.py
```

These samples are compatibility and regression candidates. They are not rule-compliance ground truth and must not be used to claim classification-society compliance.
