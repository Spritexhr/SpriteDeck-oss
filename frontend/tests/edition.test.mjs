import test from 'node:test'
import assert from 'node:assert/strict'
import { resolveEditionCopy, resolveAdminUrl } from '../src/config/edition.ts'

test('resolveEditionCopy returns multi-user server defaults when single_user_mode is false', () => {
  const copy = resolveEditionCopy(false)
  assert.equal(copy.versionBadge, 'v1.2.0')
  assert.equal(copy.loginFooterSecurity, '多用户私有隔离保护')
  assert.equal(copy.superuserTooltip, '超级管理员')
  assert.equal(copy.normalUserTooltip, '系统用户')
  assert.equal(copy.missingAnswerPromptPrefix, '教研人员按这一张卷录入解析：')
})

test('resolveEditionCopy returns single-user oss defaults when single_user_mode is true', () => {
  const copy = resolveEditionCopy(true)
  assert.equal(copy.versionBadge, 'OSS')
  assert.equal(copy.loginFooterSecurity, '单用户模式 · 个人本地数据存储')
  assert.equal(copy.superuserTooltip, '知识库所有者')
  assert.equal(copy.normalUserTooltip, '本地用户')
  assert.equal(copy.missingAnswerPromptPrefix, '通过 MCP 按本套试卷录入解析：')
})

test('resolveEditionCopy honors explicit version override', () => {
  assert.equal(resolveEditionCopy(false, '  v2.0.0  ').versionBadge, 'v2.0.0')
  assert.equal(resolveEditionCopy(true, 'v1.5.0-oss').versionBadge, 'v1.5.0-oss')
  assert.equal(resolveEditionCopy(false, '   ').versionBadge, 'v1.2.0')
  assert.equal(resolveEditionCopy(true, '').versionBadge, 'OSS')
})

test('resolveAdminUrl builds same-origin and explicit base URLs safely', () => {
  assert.equal(resolveAdminUrl('/admin/', ''), '/admin/')
  assert.equal(resolveAdminUrl('/', ''), '/admin/')
  assert.equal(resolveAdminUrl('admin/', ''), '/admin/')
  assert.equal(resolveAdminUrl('/admin/', 'https://admin.example.com/'), 'https://admin.example.com/admin/')
  assert.equal(resolveAdminUrl('/admin/sparks/subjectspark/1/change/', 'https://admin.example.com///'), 'https://admin.example.com/admin/sparks/subjectspark/1/change/')
  assert.equal(resolveAdminUrl('/', 'https://admin.example.com'), 'https://admin.example.com/')
})
