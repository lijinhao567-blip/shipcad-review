import assert from 'node:assert/strict'
import test from 'node:test'

import { NAV_ITEMS, visibleNavItems } from '../src/navigation.ts'

test('navigation keeps review workflow tabs in a stable order with icons', () => {
  assert.deepEqual(NAV_ITEMS.map((item) => item.key), [
    'dashboard',
    'projects',
    'issues',
    'reports',
    'knowledge',
    'users',
    'audit',
    'status',
  ])
  assert.equal(NAV_ITEMS.every((item) => item.icon.length > 0), true)
})

test('navigation visibility follows authentication and audit permission', () => {
  const guestTabs = visibleNavItems(false, () => false).map((item) => item.key)
  assert.deepEqual(guestTabs, ['dashboard', 'projects', 'issues', 'reports', 'status'])

  const userTabs = visibleNavItems(true, () => false).map((item) => item.key)
  assert.deepEqual(userTabs, ['dashboard', 'projects', 'issues', 'reports', 'knowledge', 'users', 'status'])

  const auditorTabs = visibleNavItems(true, (permission) => permission === 'AUDIT_VIEW').map((item) => item.key)
  assert.deepEqual(auditorTabs, [
    'dashboard',
    'projects',
    'issues',
    'reports',
    'knowledge',
    'users',
    'audit',
    'status',
  ])
})
