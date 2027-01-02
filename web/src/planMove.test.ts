import assert from 'node:assert/strict'
import { test } from 'node:test'
import { buyLink, buying, planMove } from './planMove.ts'

test('a plan card says upgrade, downgrade or active, seen from the plan the business has', () => {
  assert.deepEqual(['free', 'starter', 'standard', 'pro', 'enterprise'].map(k => planMove('standard', k)), ['down', 'down', 'now', 'up', 'up'])
  assert.equal(planMove(null, 'pro'), 'choose')
  assert.equal(planMove('custom', 'starter'), 'choose')
})
test('the checkout address keeps the plan, the period and the region, and ignores what does not exist', () => {
  assert.deepEqual(buying(buyLink('pro', 'year', 'sg')), { plan: 'pro', per: 'year', region: 'sg' })
  assert.deepEqual(buying(buyLink('starter', 'month')), { plan: 'starter', per: 'month', region: 'my' })
  assert.deepEqual(buying('#/purchase?plan=gold&for=mars'), { plan: null, per: 'month', region: 'my' })
  assert.equal(buying('#/purchase').plan, null)
})
