import test from 'node:test'
import assert from 'node:assert/strict'
import {
  buildAdminSsoUrl,
  canAccessAdmin,
  openAdminWithSso,
} from '../src/utils/adminSso.ts'

test('canAccessAdmin only allows staff or superuser accounts', () => {
  assert.equal(canAccessAdmin(null), false)
  assert.equal(canAccessAdmin(undefined), false)
  assert.equal(canAccessAdmin({ is_staff: false, is_superuser: false }), false)
  assert.equal(canAccessAdmin({ is_staff: true, is_superuser: false }), true)
  assert.equal(canAccessAdmin({ is_staff: false, is_superuser: true }), true)
  assert.equal(canAccessAdmin({ is_staff: true, is_superuser: true }), true)
})

test('buildAdminSsoUrl builds encoded same-origin and cross-subdomain URLs', () => {
  assert.equal(
    buildAdminSsoUrl('abc+1/2=3', ''),
    '/admin/sso/?ticket=abc%2B1%2F2%3D3',
  )
  assert.equal(
    buildAdminSsoUrl('tok_123', 'https://admin.example.com/'),
    'https://admin.example.com/admin/sso/?ticket=tok_123',
  )
})

test('openAdminWithSso pre-opens blank tab, clears opener, and navigates on ticket success', async () => {
  const events = []
  const fakeWin = {
    opener: { secret: true },
    closed: false,
    location: {
      replace(url) {
        events.push(['replace', url])
      },
    },
    close() {
      this.closed = true
      events.push(['close'])
    },
  }

  const ok = await openAdminWithSso('/admin/sparks/subjectspark/7/change/', {
    adminBaseUrl: 'https://admin.example.com',
    openWindow: (url, target, features) => {
      events.push(['open', url, target, features])
      return fakeWin
    },
    requestTicket: async (nextPath) => {
      events.push(['ticket', nextPath])
      return 'one_time_tok'
    },
    onError: (msg) => events.push(['error', msg]),
  })

  assert.equal(ok, true)
  assert.equal(fakeWin.opener, null)
  assert.deepEqual(events, [
    ['open', 'about:blank', '_blank', undefined],
    ['ticket', '/admin/sparks/subjectspark/7/change/'],
    ['replace', 'https://admin.example.com/admin/sso/?ticket=one_time_tok'],
  ])
})

test('openAdminWithSso closes pre-opened blank tab and reports error when ticket fails', async () => {
  let closed = false
  let errorMsg = ''
  const fakeWin = {
    opener: {},
    closed: false,
    location: { replace() {} },
    close() {
      this.closed = true
      closed = true
    },
  }

  const ok = await openAdminWithSso('/admin/', {
    adminBaseUrl: '',
    openWindow: () => fakeWin,
    requestTicket: async () => {
      throw { response: { data: { message: '当前账号未开通后台管理权限' } } }
    },
    onError: (msg) => {
      errorMsg = msg
    },
  })

  assert.equal(ok, false)
  assert.equal(closed, true)
  assert.equal(errorMsg, '当前账号未开通后台管理权限')
})

test('openAdminWithSso falls back cleanly when pre-open is blocked by browser', async () => {
  const calls = []
  const ok = await openAdminWithSso('/admin/', {
    adminBaseUrl: 'https://admin.example.com',
    openWindow: (url, target, features) => {
      calls.push([url, target, features])
      return calls.length === 1 ? null : { opener: null, closed: false, location: { replace() {} }, close() {} }
    },
    requestTicket: async () => 'fallback_tok',
    onError: (msg) => calls.push(['error', msg]),
  })

  assert.equal(ok, true)
  assert.deepEqual(calls, [
    ['about:blank', '_blank', undefined],
    ['https://admin.example.com/admin/sso/?ticket=fallback_tok', '_blank', 'noopener,noreferrer'],
  ])

  let blockedErr = ''
  const blocked = await openAdminWithSso('/admin/', {
    adminBaseUrl: '',
    openWindow: () => null,
    requestTicket: async () => 'blocked_tok',
    onError: (msg) => {
      blockedErr = msg
    },
  })
  assert.equal(blocked, false)
  assert.ok(blockedErr.includes('拦截'))
})
