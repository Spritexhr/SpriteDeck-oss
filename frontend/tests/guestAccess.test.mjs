import test from 'node:test'
import assert from 'node:assert/strict'
import {
  GUEST_READONLY_ERROR_CODE,
  buildAuthLocation,
  isCaptchaRequired,
  isGuestPreviewAllowed,
  isGuestReadonlyError,
  isInviteRequired,
  isRegistrationAllowed,
  sanitizeRedirectPath,
} from '../src/utils/guestAccess.ts'

test('guest preview and registration are disabled in single-user OSS mode', () => {
  const ossStatus = {
    success: true,
    single_user_mode: true,
    max_users: 1,
    initialized: true,
    allow_setup: false,
    guest_preview_enabled: true,
    registration_enabled: true,
    registration_requires_invite: true,
  }
  assert.equal(isGuestPreviewAllowed(ossStatus), false)
  assert.equal(isRegistrationAllowed(ossStatus), false)
  assert.equal(isCaptchaRequired({ ...ossStatus, captcha_enabled: true }), false)
})

test('guest preview and registration honor multi-user runtime flags', () => {
  const status = {
    success: true,
    single_user_mode: false,
    max_users: 0,
    initialized: true,
    allow_setup: false,
    guest_preview_enabled: true,
    registration_enabled: true,
    registration_requires_invite: true,
  }
  assert.equal(isGuestPreviewAllowed(status), true)
  assert.equal(isRegistrationAllowed(status), true)
  assert.equal(isInviteRequired(status), true)

  assert.equal(isGuestPreviewAllowed(null), false)
  assert.equal(isRegistrationAllowed(null), false)
  assert.equal(isCaptchaRequired(null), false)
  assert.equal(isCaptchaRequired({ ...status, captcha_enabled: true }), true)
  assert.equal(isCaptchaRequired({ ...status, captcha_enabled: false }), false)
  assert.equal(isInviteRequired({ ...status, registration_requires_invite: false }), false)
})

test('isGuestReadonlyError matches only 401 with guest_readonly_login_required code', () => {
  assert.equal(isGuestReadonlyError(401, { code: GUEST_READONLY_ERROR_CODE }), true)
  assert.equal(isGuestReadonlyError(401, { code: 'unauthorized' }), false)
  assert.equal(isGuestReadonlyError(403, { code: GUEST_READONLY_ERROR_CODE }), false)
  assert.equal(isGuestReadonlyError(401, null), false)
})

test('sanitizeRedirectPath blocks external/protocol-relative and login loops', () => {
  assert.equal(sanitizeRedirectPath('/questions/42?subject=3'), '/questions/42?subject=3')
  assert.equal(sanitizeRedirectPath('//evil.example.com'), '/')
  assert.equal(sanitizeRedirectPath('https://evil.example.com'), '/')
  assert.equal(sanitizeRedirectPath('/login?tab=register'), '/')
  assert.equal(sanitizeRedirectPath(''), '/')
})

test('buildAuthLocation generates clean login and register locations', () => {
  assert.deepEqual(buildAuthLocation('login', '/'), { path: '/login', query: {} })
  assert.deepEqual(buildAuthLocation('register', '/cartridges'), {
    path: '/login',
    query: { tab: 'register', redirect: '/cartridges' },
  })
  assert.deepEqual(buildAuthLocation('login', '/mindmap?id=5'), {
    path: '/login',
    query: { redirect: '/mindmap?id=5' },
  })
})
