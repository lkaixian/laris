import { test } from 'node:test'
import assert from 'node:assert/strict'
import { dayThere, setZone, tz, HOME_ZONE } from './zone.ts'

test('a date is the one where the business is, and an unknown zone means Malaysia', () => {
  const at = '2027-01-31T20:00:00Z'
  assert.equal(dayThere(at), '2027-02-01')
  setZone('America/New_York'); assert.equal(dayThere(at), '2027-01-31')
  setZone('Mars/Base'); assert.equal(tz(), HOME_ZONE)
  setZone('Europe/London'); setZone(undefined); assert.equal(tz(), HOME_ZONE)
})
