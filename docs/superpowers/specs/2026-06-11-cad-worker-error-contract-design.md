# CAD Worker 结构化错误契约设计

## 目标

让损坏、伪造或无法解析的 DXF/DWG 在 Worker、后端审查任务和审计记录中产生稳定、可识别且不泄露服务器路径的错误信息。

## 错误契约

CAD Worker 的业务错误继续使用 FastAPI 标准响应外层：

```json
{
  "detail": {
    "code": "CAD_DXF_INVALID",
    "message": "DXF 文件结构无效或已损坏",
    "operation": "parse",
    "format": "dxf"
  }
}
```

字段含义：

- `code`：稳定机器代码。
- `message`：可直接展示和记录的安全中文说明。
- `operation`：`parse` 或 `render`。
- `format`：`dxf` 或 `dwg`。

## 错误分类

- DXF 解析失败：HTTP 422，`CAD_DXF_INVALID`。
- DXF 渲染阶段读取或处理失败：HTTP 422，`CAD_DXF_RENDER_INVALID`。
- DWG 转换适配器不可用：保持 HTTP 503，使用现有明确说明。
- 未知内部异常：HTTP 422，但只返回通用业务说明，不透传异常类名、绝对路径、命令行或堆栈。

## 后端消费

`CadWorkerClient` 捕获 Worker 的非 2xx 响应，解析 `detail.code` 和 `detail.message`，抛出专用 `CadWorkerException`。异常消息固定为：

```text
CAD_DXF_INVALID: DXF 文件结构无效或已损坏
```

审查任务现有失败处理继续使用该消息写入 `ReviewTask.errorMessage`、失败步骤和审计日志，不改变任务状态机或重试流程。

如果 Worker 返回旧格式、非 JSON 或缺失字段，后端使用 `CAD_WORKER_ERROR: CAD Worker 请求失败（HTTP <status>）`，不得回退到原始响应正文。

## 验证

- Worker API 测试验证损坏 DXF 的 parse/render 响应字段及 HTTP 422。
- Worker API 测试验证响应中不存在临时目录、UUID 文件名、`Temp`、反斜杠路径或底层异常文本。
- 后端单元测试使用本地 HTTP 测试服务返回结构化错误，验证 `CadWorkerClient` 抛出稳定异常。
- 后端单元测试验证非 JSON 响应走安全降级，不包含原始响应正文。
- 现有任务重试 E2E 继续验证损坏 DXF 任务失败、PARSE 步骤失败和重试行为。
