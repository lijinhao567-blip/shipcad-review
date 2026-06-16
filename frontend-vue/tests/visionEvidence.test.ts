import assert from 'node:assert/strict'
import test from 'node:test'

import { formatVisionEvidence, summarizeVisionEvidenceSet } from '../src/visionEvidence.ts'

test('formats YOLO evidence with class confidence box and model identity', () => {
  const text = formatVisionEvidence({
    evidenceType: 'YOLO_SYMBOL',
    sourceId: 'symbol:title_block#0',
    sourceLabel: 'vision_worker.yolov8',
    summary: 'detected title block',
    confidence: 0.873,
    payloadJson: JSON.stringify({
      className: 'title_block',
      confidence: 0.873,
      xyxy: [10, 20, 110, 80],
      engine: 'ultralytics-yolov8',
      inputSource: 'rendered-version-image',
    }),
  })

  assert.equal(
    text,
    'YOLO视觉证据 / title_block / 置信度 0.87 / 像素框 [10.0, 20.0, 110.0, 80.0] / 来源 rendered-version-image / 引擎 ultralytics-yolov8',
  )
})

test('summarizes empty YOLO evidence without pretending detection succeeded', () => {
  assert.equal(
    summarizeVisionEvidenceSet([]),
    '当前版本暂无YOLO视觉证据；这表示尚未运行检测或模型未识别到符号，不应解读为图纸不存在相关符号。',
  )
})

test('summarizes YOLO evidence set for demo quality explanation', () => {
  const summary = summarizeVisionEvidenceSet([
    {
      evidenceType: 'YOLO_SYMBOL',
      sourceId: 'symbol:title_block#0',
      sourceLabel: 'vision_worker.yolov8',
      confidence: 0.91,
      payloadJson: JSON.stringify({ className: 'title_block' }),
    },
    {
      evidenceType: 'YOLO_SYMBOL',
      sourceId: 'symbol:welding_symbol#1',
      sourceLabel: 'vision_worker.yolov8',
      confidence: 0.43,
      payloadJson: JSON.stringify({ className: 'welding_symbol' }),
    },
  ])

  assert.equal(summary, 'YOLO视觉证据 2 条 / 最高置信度 0.91 / 类别 title_block、welding_symbol；当前仅作为视觉证据来源，不单独判定审图结论。')
})
