import test from 'node:test'
import assert from 'node:assert/strict'
import {
  clampDragOffset,
  compactDragTrail,
  computeMaxDragPx,
  toNaturalOffsetX,
} from '../src/utils/sliderCaptcha.ts'

test('clampDragOffset keeps value safely within [0, maxPx]', () => {
  assert.equal(clampDragOffset(-12, 200), 0)
  assert.equal(clampDragOffset(80, 200), 80)
  assert.equal(clampDragOffset(240, 200), 200)
  assert.equal(clampDragOffset(Number.NaN, 200), 0)
})

test('computeMaxDragPx and toNaturalOffsetX scale cleanly across viewport sizes', () => {
  assert.equal(computeMaxDragPx(320, 320, 56), 264)
  assert.equal(Math.round(computeMaxDragPx(356, 320, 56)), Math.round(264 * (356 / 320)))
  assert.equal(computeMaxDragPx(320, 320, 56, 40), 264)
  assert.equal(computeMaxDragPx(320, 320, 56, 70), 250)
  assert.equal(toNaturalOffsetX(160, 320, 320), 160)
  assert.equal(toNaturalOffsetX(178, 356, 320), 160)
  assert.equal(toNaturalOffsetX(100, 0, 320), 0)
})

test('compactDragTrail preserves first and last sample while bounding length', () => {
  const trail = Array.from({ length: 120 }, (_, i) => ({ x: i * 2, t: i * 10 }))
  const compacted = compactDragTrail(trail, 20)
  assert.equal(compacted.length, 20)
  assert.deepEqual(compacted[0], trail[0])
  assert.deepEqual(compacted[compacted.length - 1], trail[trail.length - 1])
})
