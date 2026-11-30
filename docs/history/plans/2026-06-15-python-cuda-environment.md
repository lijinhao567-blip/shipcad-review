# Python/CUDA 环境复现实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**目标：** 提供一条可重复执行的 Windows PowerShell 命令，在项目所在磁盘创建 Python 3.13 虚拟环境、安装三类 Worker 依赖，并对 CPU 或 CUDA 12.8 配置进行明确验收。

**架构：** PowerShell 仅负责编排环境创建和包安装；Python 校验器负责收集版本、CUDA、GPU 和依赖状态并返回机器可读结果。通用 requirements 保持 CPU/CI 兼容，CUDA 工作站通过显式 profile 从 PyTorch 官方索引覆盖安装 GPU wheel。

**技术栈：** PowerShell 7/Windows PowerShell、Python 3.13、pip、PyTorch 2.11.0、TorchVision 0.26.0、pytest。

---

### 任务 1：建立可测试的 Python 环境校验器

**文件：**
- 新建：`tools/verify_python_environment.py`
- 新建：`tools/tests/test_verify_python_environment.py`

- [ ] **步骤 1：先写校验规则的失败测试**

在 `tools/tests/test_verify_python_environment.py` 写入：

```python
from tools.environment.verify_python_environment import validate_environment


def valid_report() -> dict:
    return {
        "python": "3.13.3",
        "torch": "2.11.0+cu128",
        "torchvision": "0.26.0+cu128",
        "ultralytics": "8.4.61",
        "cudaAvailable": True,
        "cudaRuntime": "12.8",
        "gpuName": "NVIDIA GeForce RTX 4050 Laptop GPU",
    }


def test_accepts_valid_cuda128_environment() -> None:
    assert validate_environment(valid_report(), profile="cuda128") == []


def test_rejects_silent_cpu_fallback_for_cuda_profile() -> None:
    report = valid_report()
    report["torch"] = "2.11.0+cpu"
    report["cudaAvailable"] = False

    errors = validate_environment(report, profile="cuda128")

    assert "CUDA profile requires torch 2.11.0+cu128" in errors
    assert "CUDA profile requires torch.cuda.is_available() == True" in errors


def test_cpu_profile_does_not_require_cuda() -> None:
    report = valid_report()
    report.update(
        {
            "torch": "2.11.0",
            "torchvision": "0.26.0",
            "cudaAvailable": False,
            "cudaRuntime": "",
            "gpuName": "",
        }
    )

    assert validate_environment(report, profile="cpu") == []


def test_rejects_wrong_python_or_package_pair() -> None:
    report = valid_report()
    report["python"] = "3.12.9"
    report["torchvision"] = "0.25.0+cu128"

    errors = validate_environment(report, profile="cuda128")

    assert "Python 3.13 is required" in errors
    assert "torchvision 0.26.0+cu128 is required" in errors
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_verify_python_environment.py -q
```

预期：测试因 `tools.environment.verify_python_environment` 不存在而失败。

- [ ] **步骤 3：实现环境采集和校验**

在 `tools/verify_python_environment.py` 实现以下接口：

```python
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys


PROFILES = ("cpu", "cuda128")


def collect_environment() -> dict:
    import torch
    import torchvision
    import ultralytics

    cuda_available = torch.cuda.is_available()
    return {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "torchvision": torchvision.__version__,
        "ultralytics": ultralytics.__version__,
        "cudaAvailable": cuda_available,
        "cudaRuntime": torch.version.cuda or "",
        "gpuName": torch.cuda.get_device_name(0) if cuda_available else "",
    }


def validate_environment(report: dict, *, profile: str) -> list[str]:
    if profile not in PROFILES:
        raise ValueError(f"unsupported environment profile: {profile}")

    errors: list[str] = []
    if not str(report["python"]).startswith("3.13."):
        errors.append("Python 3.13 is required")

    if profile == "cuda128":
        if report["torch"] != "2.11.0+cu128":
            errors.append("CUDA profile requires torch 2.11.0+cu128")
        if report["torchvision"] != "0.26.0+cu128":
            errors.append("torchvision 0.26.0+cu128 is required")
        if report["cudaRuntime"] != "12.8":
            errors.append("CUDA profile requires CUDA runtime 12.8")
        if report["cudaAvailable"] is not True:
            errors.append(
                "CUDA profile requires torch.cuda.is_available() == True"
            )
        if not str(report["gpuName"]).strip():
            errors.append("CUDA profile requires a detected GPU name")
    else:
        if not str(report["torch"]).startswith("2.11.0"):
            errors.append("torch 2.11.0 is required")
        if not str(report["torchvision"]).startswith("0.26.0"):
            errors.append("torchvision 0.26.0 is required")
    return errors


def pip_check() -> tuple[int, str]:
    result = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True,
        text=True,
        check=False,
    )
    output = (result.stdout + result.stderr).strip()
    return result.returncode, output


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", choices=PROFILES, required=True)
    args = parser.parse_args()

    report = collect_environment()
    pip_status, pip_output = pip_check()
    report["pipCheck"] = pip_output
    errors = validate_environment(report, profile=args.profile)
    if pip_status != 0:
        errors.append("pip check failed")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **步骤 4：运行单元测试**

运行：

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_verify_python_environment.py -q
```

预期：4 个测试全部通过。

- [ ] **步骤 5：提交校验器**

```powershell
git add tools/verify_python_environment.py tools/tests/test_verify_python_environment.py
git commit -m "feat: add Python environment verification"
```

### 任务 2：实现项目磁盘内的环境安装脚本

**文件：**
- 新建：`deploy/setup-python-env.ps1`
- 新建：`tools/tests/test_setup_python_env_script.py`

- [ ] **步骤 1：先写脚本契约测试**

在 `tools/tests/test_setup_python_env_script.py` 写入：

```python
from pathlib import Path


SCRIPT = Path("deploy/setup-python-env.ps1")


def test_setup_script_keeps_temp_and_cache_inside_project() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    assert '".run\\python-temp"' in text
    assert '".tools\\pip-cache"' in text
    assert '$env:TEMP = $tempRoot' in text
    assert '$env:TMP = $tempRoot' in text
    assert '$env:PIP_CACHE_DIR = $pipCache' in text


def test_setup_script_uses_explicit_cuda_wheels_and_verifier() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    assert "https://download.pytorch.org/whl/cu128" in text
    assert "torch==2.11.0+cu128" in text
    assert "torchvision==0.26.0+cu128" in text
    assert "tools\\verify_python_environment.py" in text
    assert "--profile" in text


def test_recreate_guard_only_targets_repository_venv() -> None:
    text = SCRIPT.read_text(encoding="utf-8")

    assert '$venvRoot = Join-Path $projectRoot ".venv"' in text
    assert '$resolvedVenv -ne $expectedVenv' in text
    assert "Refusing to remove an unexpected virtual environment path" in text
```

- [ ] **步骤 2：运行测试并确认失败**

运行：

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_setup_python_env_script.py -q
```

预期：测试因 `deploy/setup-python-env.ps1` 不存在而失败。

- [ ] **步骤 3：实现 PowerShell 安装脚本**

`deploy/setup-python-env.ps1` 必须包含以下行为：

```powershell
param(
    [ValidateSet("cpu", "cuda128")]
    [string]$Profile = "cuda128",
    [string]$PythonLauncher = "py",
    [string[]]$PythonLauncherArgs = @("-3.13"),
    [switch]$Recreate
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$venvRoot = Join-Path $projectRoot ".venv"
$tempRoot = Join-Path $projectRoot ".run\python-temp"
$pipCache = Join-Path $projectRoot ".tools\pip-cache"
$expectedVenv = [System.IO.Path]::GetFullPath($venvRoot)

New-Item -ItemType Directory -Force -Path $tempRoot, $pipCache | Out-Null
$env:TEMP = $tempRoot
$env:TMP = $tempRoot
$env:PIP_CACHE_DIR = $pipCache

if ($Recreate -and (Test-Path -LiteralPath $venvRoot)) {
    $resolvedVenv = [System.IO.Path]::GetFullPath(
        (Resolve-Path -LiteralPath $venvRoot).Path
    )
    if ($resolvedVenv -ne $expectedVenv) {
        throw "Refusing to remove an unexpected virtual environment path: $resolvedVenv"
    }
    Remove-Item -LiteralPath $resolvedVenv -Recurse -Force
}

if (-not (Test-Path -LiteralPath $venvRoot)) {
    & $PythonLauncher @PythonLauncherArgs -m venv $venvRoot
    if ($LASTEXITCODE -ne 0) {
        throw "Python 3.13 virtual environment creation failed."
    }
}

$python = Join-Path $venvRoot "Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Virtual environment Python was not created: $python"
}

& $python -m pip install --upgrade pip
& $python -m pip install `
    -r (Join-Path $projectRoot "cad_worker\requirements.txt") `
    -r (Join-Path $projectRoot "vision_worker\requirements.txt") `
    -r (Join-Path $projectRoot "ocr_worker\requirements.txt")

if ($Profile -eq "cuda128") {
    & $python -m pip install `
        --force-reinstall `
        --no-deps `
        --index-url https://download.pytorch.org/whl/cu128 `
        torch==2.11.0+cu128 `
        torchvision==0.26.0+cu128
}

& $python (Join-Path $projectRoot "tools\check_python_requirements.py")
if ($LASTEXITCODE -ne 0) {
    throw "Pinned requirement validation failed."
}

& $python (Join-Path $projectRoot "tools\verify_python_environment.py") `
    --profile $Profile
if ($LASTEXITCODE -ne 0) {
    throw "Python environment verification failed."
}
```

每次外部命令后都检查 `$LASTEXITCODE`。安装 requirements、CUDA wheel 和两个校验器中任一步失败，脚本必须立即以非零状态结束。

- [ ] **步骤 4：运行脚本契约测试**

运行：

```powershell
.\.venv\Scripts\python.exe -m pytest tools\tests\test_setup_python_env_script.py -q
```

预期：3 个测试全部通过。

- [ ] **步骤 5：在现有环境上执行非破坏性 CUDA 验证**

运行：

```powershell
.\deploy\setup-python-env.ps1 -Profile cuda128
```

预期输出必须包含：

```text
"python": "3.13.
"torch": "2.11.0+cu128"
"torchvision": "0.26.0+cu128"
"cudaAvailable": true
"cudaRuntime": "12.8"
"gpuName": "NVIDIA GeForce RTX 4050 Laptop GPU"
No broken requirements found.
```

- [ ] **步骤 6：提交安装脚本**

```powershell
git add deploy/setup-python-env.ps1 tools/tests/test_setup_python_env_script.py
git commit -m "feat: add reproducible Python CUDA setup"
```

### 任务 3：补充环境文档和常用命令

**文件：**
- 新建：`docs/python_environment.md`
- 修改：`README.md`
- 修改：`THIRD_PARTY_LICENSES.md`

- [ ] **步骤 1：编写环境说明**

`docs/python_environment.md` 必须说明：

````markdown
# Python 环境

标准开发版本为 Python 3.13。

NVIDIA 工作站：

```powershell
.\deploy\setup-python-env.ps1 -Profile cuda128 -Recreate
```

CPU/CI 兼容环境：

```powershell
.\deploy\setup-python-env.ps1 -Profile cpu -Recreate
```

脚本把临时文件放入 `.run/python-temp`，把 pip 缓存放入
`.tools/pip-cache`。两个目录均位于项目所在磁盘，避免依赖系统盘临时空间。

`cuda128` profile 必须检测到 PyTorch 2.11.0+cu128、TorchVision
0.26.0+cu128、CUDA 12.8 和可用 NVIDIA GPU。校验失败会终止，不会自动退回 CPU。
````

- [ ] **步骤 2：更新入口文档和许可证说明**

在 `README.md` 的开发环境入口增加：

```markdown
- [Python 3.13 与 CUDA 环境](docs/python_environment.md)
```

在 `THIRD_PARTY_LICENSES.md` 的 PyTorch/TorchVision 条目后补充：CUDA wheel 仅由 `deploy/setup-python-env.ps1 -Profile cuda128` 从 PyTorch 官方索引安装，通用 requirements 和 Linux CI 不强制 CUDA。

- [ ] **步骤 3：运行环境相关回归**

运行：

```powershell
.\.venv\Scripts\python.exe -m pytest `
  tools\tests\test_verify_python_environment.py `
  tools\tests\test_setup_python_env_script.py -q
.\.venv\Scripts\python.exe tools\check_python_requirements.py
.\.venv\Scripts\python.exe tools\verify_python_environment.py --profile cuda128
```

预期：全部通过，且 CUDA 校验明确显示 RTX 4050 和 CUDA 12.8。

- [ ] **步骤 4：提交文档**

```powershell
git add README.md docs/python_environment.md THIRD_PARTY_LICENSES.md
git commit -m "docs: document Python CUDA environment"
```

### 任务 4：执行完整 Python 回归

**文件：**
- 不修改文件

- [ ] **步骤 1：为 pytest 临时目录指定项目磁盘路径**

```powershell
$baseTemp = Join-Path (Resolve-Path '.run').Path 'pytest-python-env'
New-Item -ItemType Directory -Force -Path $baseTemp | Out-Null
$env:TEMP = (Resolve-Path '.run').Path
$env:TMP = (Resolve-Path '.run').Path
```

- [ ] **步骤 2：运行全部 Python 测试**

```powershell
.\.venv\Scripts\python.exe -m pytest `
  cad_worker\tests `
  ocr_worker\tests `
  vision_worker\tests `
  tools\tests `
  --basetemp $baseTemp -q
```

预期：全部测试通过；若仍出现 Starlette `TestClient` 弃用警告，只记录为现有依赖升级风险，不在本计划内顺带重构。

- [ ] **步骤 3：确认工作树只含计划内变更**

```powershell
git status --short
```

预期：没有测试生成物、模型权重、下载文件或虚拟环境进入 Git。
