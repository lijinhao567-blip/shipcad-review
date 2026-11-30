import assert from 'node:assert/strict'
import test from 'node:test'

import {
  COMPONENT_BASELINES,
  DESIGN_REGISTER,
  pageChromeFor,
  statusTone,
  toneClass,
} from '../src/designSystem.ts'
import { NAV_ITEMS } from '../src/navigation.ts'

test('design register stays aligned with a dense product review console', () => {
  assert.equal(DESIGN_REGISTER.register, 'product')
  assert.equal(DESIGN_REGISTER.surface, 'professional-review-console')
  assert.equal(DESIGN_REGISTER.density, 8)
  assert.equal(DESIGN_REGISTER.motion, 2)
  assert.equal(DESIGN_REGISTER.variance, 4)
})

test('component baselines define reusable surfaces for the redesign', () => {
  const names = COMPONENT_BASELINES.map((item) => item.name)

  assert.deepEqual(names, [
    'AppShell',
    'UiPanel',
    'UiMetric',
    'UiStatusChip',
    'UiTableShell',
    'UiEmptyState',
  ])
  assert.equal(COMPONENT_BASELINES.every((item) => item.className.startsWith('ui-') || item.className === 'shell'), true)
})

test('every navigation tab has page chrome metadata', () => {
  for (const item of NAV_ITEMS) {
    const chrome = pageChromeFor(item.key)
    assert.equal(chrome.title, item.label)
    assert.equal(chrome.detail.length > 12, true)
    assert.equal(toneClass(chrome.tone).startsWith('tone-'), true)
  }
})

test('status tones map operational states to semantic UI tones', () => {
  assert.equal(statusTone('FINISHED'), 'success')
  assert.equal(statusTone('RUNNING'), 'info')
  assert.equal(statusTone('SKIPPED'), 'warning')
  assert.equal(statusTone('FAILED'), 'danger')
  assert.equal(statusTone('unexpected'), 'neutral')
})
