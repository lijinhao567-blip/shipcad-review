# Third-Party Licenses

This project is licensed under GNU AGPL-3.0. Third-party dependencies keep their own licenses.

## Core Runtime

| Component | Purpose | License Notes |
|---|---|---|
| Spring Boot | Backend framework | Apache-2.0 |
| Spring Data JPA | Persistence layer | Apache-2.0 |
| Spring Data Redis | Redis protocol queue integration | Apache-2.0 |
| Lettuce | Redis client used by Spring Data Redis | MIT |
| AWS SDK for Java v2 S3 | S3-compatible object storage adapter | Apache-2.0 |
| Flyway Community | H2 schema migration | Apache-2.0 |
| springdoc-openapi | OpenAPI UI | Apache-2.0 |
| Easy Rules | Rule engine | MIT |
| H2 Database | Development database | MPL-2.0 / EPL-1.0 |
| Dameng DmJdbcDriver8 | Optional DM8 production JDBC driver | Apache-2.0 |
| Dameng Hibernate 6.6 Dialect | Optional DM8 production Hibernate dialect | Apache-2.0 |
| Vue | Frontend framework | MIT |
| Vite | Frontend build tool | MIT |
| Lucide Vue (`@lucide/vue`) | Frontend navigation and action icons | ISC |
| ezdxf | DXF parsing | MIT |
| [jsonschema 4.26.0](https://pypi.org/project/jsonschema/4.26.0/) | JSON Schema Draft 2020-12 validation for dataset-factory scenario inputs | MIT |
| FastAPI | Python API framework | MIT |
| Uvicorn | ASGI server | BSD-3-Clause |
| PyYAML 6.0.3 | Runtime dataset configuration generation for YOLO training | MIT |
| PyTorch 2.11.0 | Vision model training and inference runtime | BSD-3-Clause; local NVIDIA setup uses the official CUDA 12.8 wheel index |
| TorchVision 0.26.0 | PyTorch vision operators used by Ultralytics | BSD-3-Clause; version paired with PyTorch 2.11.0 |
| dxf-viewer | Main DXF WebGL preview viewer | MPL-2.0 |
| Matplotlib | CAD Worker DXF-to-PNG rendering | Matplotlib License / PSF-style |
| Valkey | Redis protocol task queue service in deployment skeletons | BSD-3-Clause |
| redis-windows-fork | Development-only Windows Redis-compatible server used by `deploy/run-redis-queue-e2e.ps1` | MIT |
| MinIO | Optional S3-compatible object storage service for self-hosted deployments | AGPL-3.0 or commercial license |

## Development And CI Services

| Component | Purpose | License Notes |
|---|---|---|
| GitHub Dependabot | Hosted dependency update service used after repository publication | GitHub service; not part of the distributed runtime |
| GitHub Dependency Review Action | Pull-request dependency vulnerability review | MIT; uses GitHub dependency graph services |
| GitHub CodeQL Action | Static security analysis workflow | MIT |
| GitHub CodeQL CLI and query packs | Analysis engine used by the CodeQL workflow | GitHub CodeQL Terms and Conditions; CI-only, not distributed with the product |
| Anchore SBOM Action | CI generation of SPDX source SBOM artifacts | Apache-2.0; wraps Syft in GitHub Actions |
| Syft | SBOM generation engine used by the Anchore action | Apache-2.0 |
| Gitleaks CLI | Local and CI secret scanning for Git history | MIT; downloaded from official releases and verified by SHA-256 |
| GitHub CLI | Development-only repository publication and administration client | MIT; local tool is downloaded to `.tools` and not distributed with the product |

## CAD And AI

| Component | Purpose | License Notes |
|---|---|---|
| GNU LibreDWG | Optional DWG to DXF conversion | GPLv3+ |
| Ultralytics YOLOv8 | Optional symbol detection worker | AGPL-3.0 or Enterprise License |
| Ultralytics `yolov8n.pt` base weight | COCO-pretrained initialization for the Phase 1 synthetic baseline | Official `ultralytics/assets` v8.4.0 release asset; AGPL-3.0/Ultralytics licensing applies; downloaded locally only and not redistributed |
| Pillow | Image loading in vision and OCR workers | HPND |
| Tesseract OCR | Optional OCR worker engine | Apache-2.0 |
| CVAT | Candidate dataset annotation platform | MIT |
| Label Studio | Candidate dataset annotation platform | Apache-2.0 |
| PaddleOCR | Candidate OCR engine | Apache-2.0 |
| OpenCV | Candidate image processing toolkit | Apache-2.0 |
| Apache Jena | Candidate knowledge graph framework | Apache-2.0 |
| Eclipse RDF4J | Candidate RDF framework | EDL-1.0 / BSD-style ecosystem |
| Drools | Candidate advanced rule engine | Apache-2.0 |

## External Dataset Candidates

The following CAD files are referenced by immutable URLs in `datasets/external/manifest.json` and `datasets/external/dwg_manifest.json` but are not distributed in this repository. Validation downloads them only into the ignored `.run/` cache.

| Candidate | Purpose | License Notes |
|---|---|---|
| Baby AUV `mech/baby.dxf` | Dense real-world CAD parser and preview compatibility candidate | CC-BY-SA-4.0; attribution and share-alike obligations apply if redistributed |
| rc_boat_hull `dxf/03__tunnel_hull.dxf` | Small real-world hull profile compatibility candidate | MIT; retain copyright and permission notice if redistributed |
| LibreDWG `test/test-data/*.dwg` | Official DWG decode/conversion regression candidates | GPL-3.0-or-later; remote-cache-only, do not vendor without explicit release review |
| Oxcart engineering drawings | Frozen independent `title_block` vision test referenced by `datasets/vision/public_test_manifest.json` | GPL-3.0-only; pinned to commit `8b985484d738cbd412e027a4a9271681ee155cae`; manifest-only, generated files remain under ignored `.run/` storage |

## Locally Downloaded AI Assets

The following asset is required only for local training and remains under the ignored `.tools/downloads/` directory:

| Asset | Official source | Retrieved | SHA-256 | Purpose |
|---|---|---|---|---|
| `yolov8n.pt` | [Ultralytics assets v8.4.0](https://github.com/ultralytics/assets/releases/download/v8.4.0/yolov8n.pt) | 2026-06-13 | `f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36` | Phase 1 transfer-learning initialization; not a ShipCAD-trained model |
| `yolo26n.pt` | [Ultralytics assets v8.4.0](https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n.pt) | 2026-06-14 | `9b09cc8bf347f0fc8a5f7657480587f25db09b34bf33b0652110fb03a8ad4fef` | Temporary Ultralytics AMP compatibility check; contained inside the ignored per-run directory and not redistributed |

## Repository Policy

- Do not commit proprietary CAD drawings.
- Do not commit trained model weights such as `.pt`, `.onnx`, or TensorRT engine files.
- Do not commit locally installed SDKs, system binaries, virtual environments, or generated databases.
- Do not vendor external dataset candidates unless their license, attribution, redistribution impact, and repository placement have been explicitly reviewed.
- If a dependency is added, update this file and mention whether it is required, optional, or development-only.
