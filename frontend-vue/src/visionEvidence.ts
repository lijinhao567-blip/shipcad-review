export type VisionEvidenceLike = {
  evidenceType?: string
  sourceId?: string
  sourceLabel?: string
  summary?: string
  payloadJson?: string
  confidence?: number | null
}

type VisionPayload = {
  className?: unknown
  confidence?: unknown
  xyxy?: unknown
  inputSource?: unknown
  engine?: unknown
}

export function formatVisionEvidence(evidence: VisionEvidenceLike): string {
  const payload = parseVisionPayload(evidence.payloadJson)
  const className = stringValue(payload.className) || classFromSourceId(evidence.sourceId) || 'unknown'
  const confidence = numberValue(payload.confidence) ?? numberValue(evidence.confidence)
  const xyxy = numberArray(payload.xyxy)
  const inputSource = stringValue(payload.inputSource)
  const engine = stringValue(payload.engine) || evidence.sourceLabel || ''

  const parts = [
    'YOLO视觉证据',
    className,
    confidence == null ? '' : `置信度 ${confidence.toFixed(2)}`,
    xyxy.length === 4 ? `像素框 [${xyxy.map((value) => value.toFixed(1)).join(', ')}]` : '',
    inputSource ? `来源 ${inputSource}` : '',
    engine ? `引擎 ${engine}` : '',
  ].filter(Boolean)
  return parts.join(' / ')
}

export function summarizeVisionEvidenceSet(evidences: VisionEvidenceLike[]): string {
  const yoloEvidences = evidences.filter((evidence) => evidence.evidenceType === 'YOLO_SYMBOL')
  if (!yoloEvidences.length) {
    return '当前版本暂无YOLO视觉证据；这表示尚未运行检测或模型未识别到符号，不应解读为图纸不存在相关符号。'
  }

  const classes = [...new Set(yoloEvidences.map((evidence) => {
    const payload = parseVisionPayload(evidence.payloadJson)
    return stringValue(payload.className) || classFromSourceId(evidence.sourceId) || 'unknown'
  }))].sort((left, right) => left.localeCompare(right))
  const confidences = yoloEvidences
    .map((evidence) => numberValue(parseVisionPayload(evidence.payloadJson).confidence) ?? numberValue(evidence.confidence))
    .filter((value): value is number => value != null)
  const maxConfidence = confidences.length ? Math.max(...confidences).toFixed(2) : '-'

  return `YOLO视觉证据 ${yoloEvidences.length} 条 / 最高置信度 ${maxConfidence} / 类别 ${classes.join('、')}；当前仅作为视觉证据来源，不单独判定审图结论。`
}

function parseVisionPayload(payloadJson?: string): VisionPayload {
  if (!payloadJson) return {}
  try {
    const parsed = JSON.parse(payloadJson)
    return parsed && typeof parsed === 'object' ? parsed as VisionPayload : {}
  } catch {
    return {}
  }
}

function classFromSourceId(sourceId?: string): string {
  const match = (sourceId ?? '').match(/^symbol:([^#]+)#/)
  return match?.[1] ?? ''
}

function stringValue(value: unknown): string {
  return typeof value === 'string' && value.trim() ? value.trim() : ''
}

function numberValue(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function numberArray(value: unknown): number[] {
  return Array.isArray(value) && value.every((item) => typeof item === 'number' && Number.isFinite(item))
    ? value
    : []
}
