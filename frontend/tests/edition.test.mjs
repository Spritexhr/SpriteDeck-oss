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
  assert.equal(copy.cartridgeSubtitle, '按需插拔私有题库、笔记与导图卡带，支持口令分享与版本更新')
  assert.equal(copy.cartridgeEmptySlotsHint, '前往「卡带广场」挑选公开卡带，或点击上方「口令兑换」一键插卡。')
  assert.equal(copy.cartridgeBuilderSubtitle, '自由组合你的私有试卷、学科笔记与思维导图，一键打包为可插拔、可分享的复习卡带')
  assert.equal(copy.cartridgeBuilderPublishHint, '发布后可立刻生成分享口令或上架卡带广场')
  assert.equal(copy.cartridgePublishSubtitle, '每次发布都会生成不可变快照，已插卡用户可自行选择升级')
})

test('resolveEditionCopy returns single-user oss defaults when single_user_mode is true', () => {
  const copy = resolveEditionCopy(true)
  assert.equal(copy.versionBadge, 'OSS')
  assert.equal(copy.loginAccountHint, '')
  assert.equal(copy.loginFooterSecurity, '个人本地数据存储')
  assert.equal(copy.superuserTooltip, '知识库所有者')
  assert.equal(copy.normalUserTooltip, '本地用户')
  assert.equal(copy.missingAnswerPromptPrefix, '通过 MCP 按本套试卷录入解析：')
  assert.equal(copy.cartridgeSubtitle, '按需插拔个人知识卡带，支持 .spritedeck 离线包导入导出与版本快照')
  assert.equal(copy.cartridgeEmptySlotsHint, '点击上方「导入离线包」导入 .spritedeck 卡带，或在「卡带工坊」制作并发布你的个人卡带。')
  assert.equal(copy.cartridgeBuilderSubtitle, '自由组合你的私有试卷、学科笔记与思维导图，打包为可插拔版本快照并导出 .spritedeck 离线包')
  assert.equal(copy.cartridgeBuilderPublishHint, '发布后即可在卡带盒热插拔，并支持导出 .spritedeck 离线包')
  assert.equal(copy.cartridgePublishSubtitle, '每次发布都会生成不可变快照，支持在卡带盒升级或导出 .spritedeck 离线包')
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
