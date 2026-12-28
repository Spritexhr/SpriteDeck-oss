import test from 'node:test'
import assert from 'node:assert/strict'
import { resolveRenderedScheme, computeNextStoredTheme } from '../src/composables/useTheme.ts'

test('resolveRenderedScheme follows system preference when no stored override exists', () => {
  assert.equal(resolveRenderedScheme(null, false), 'light')
  assert.equal(resolveRenderedScheme(null, true), 'dark')
})

test('resolveRenderedScheme honors explicit stored override regardless of OS preference', () => {
  assert.equal(resolveRenderedScheme('dark', false), 'dark')
  assert.equal(resolveRenderedScheme('light', true), 'light')
})

test('computeNextStoredTheme pins opposite scheme and clears override when matching OS again', () => {
  // OS light, currently light -> pin dark
  assert.equal(computeNextStoredTheme(false, false), 'dark')
  // OS light, currently dark -> revert to system (null)
  assert.equal(computeNextStoredTheme(true, false), null)
  // OS dark, currently dark -> pin light
  assert.equal(computeNextStoredTheme(true, true), 'light')
  // OS dark, currently light -> revert to system (null)
  assert.equal(computeNextStoredTheme(false, true), null)
})
