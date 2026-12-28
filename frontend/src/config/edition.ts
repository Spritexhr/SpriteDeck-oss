export interface EditionCopy {
  loginSubtitle: string
  setupSubtitle: string
  loginAccountHint: string
  setupAccountHint: string
  loginFooterSecurity: string
  versionBadge: string
  superuserTooltip: string
  normalUserTooltip: string
  missingAnswerPromptPrefix: string
  cartridgeSubtitle: string
  cartridgeEmptySlotsHint: string
  cartridgeBuilderSubtitle: string
  cartridgeBuilderPublishHint: string
  cartridgePublishSubtitle: string
}

const getMetaEnv = (): Record<string, string | undefined> | undefined => {
  return (import.meta as { env?: Record<string, string | undefined> }).env
}

export const resolveEditionCopy = (
  isSingleUserMode: boolean,
  configuredVersion?: string,
): EditionCopy => {
  const version = (configuredVersion ?? '').trim()

  if (isSingleUserMode) {
    return {
      loginSubtitle: '个人智能题库与错题复盘工作台',
      setupSubtitle: '首次启动初始化 · 创建唯一本地账号',
      loginAccountHint: '单用户模式 · 已关闭公开注册，仅允许唯一账号登录',
      setupAccountHint: '也可通过环境变量 INIT_ADMIN_USERNAME / INIT_ADMIN_PASSWORD 或 CLI 命令初始化',
      loginFooterSecurity: '单用户模式 · 个人本地数据存储',
      versionBadge: version || 'OSS',
      superuserTooltip: '知识库所有者',
      normalUserTooltip: '本地用户',
      missingAnswerPromptPrefix: '通过 MCP 按本套试卷录入解析：',
      cartridgeSubtitle: '按需插拔个人知识卡带，支持 .spritedeck 离线包导入导出与版本快照',
      cartridgeEmptySlotsHint: '点击上方「导入离线包」导入 .spritedeck 卡带，或在「卡带工坊」制作并发布你的个人卡带。',
      cartridgeBuilderSubtitle: '自由组合你的私有试卷、学科笔记与思维导图，打包为可插拔版本快照并导出 .spritedeck 离线包',
      cartridgeBuilderPublishHint: '发布后即可在卡带盒热插拔，并支持导出 .spritedeck 离线包',
      cartridgePublishSubtitle: '每次发布都会生成不可变快照，支持在卡带盒升级或导出 .spritedeck 离线包',
    }
  }

  return {
    loginSubtitle: '多用户智能题库与错题复盘工作台',
    setupSubtitle: '首次启动初始化 · 创建管理员账号',
    loginAccountHint: '系统已关闭自主注册，账号由管理员在后台统一添加与分配',
    setupAccountHint: '也可通过命令行创建管理员账号',
    loginFooterSecurity: '多用户私有隔离保护',
    versionBadge: version || 'v1.2.0',
    superuserTooltip: '超级管理员',
    normalUserTooltip: '系统用户',
    missingAnswerPromptPrefix: '教研人员按这一张卷录入解析：',
    cartridgeSubtitle: '按需插拔私有题库、笔记与导图卡带，支持口令分享与版本更新',
    cartridgeEmptySlotsHint: '前往「卡带广场」挑选公开卡带，或点击上方「口令兑换」一键插卡。',
    cartridgeBuilderSubtitle: '自由组合你的私有试卷、学科笔记与思维导图，一键打包为可插拔、可分享的复习卡带',
    cartridgeBuilderPublishHint: '发布后可立刻生成分享口令或上架卡带广场',
    cartridgePublishSubtitle: '每次发布都会生成不可变快照，已插卡用户可自行选择升级',
  }
}

export const getEditionCopy = (isSingleUserMode: boolean): EditionCopy => {
  const env = getMetaEnv()
  return resolveEditionCopy(isSingleUserMode, env?.VITE_APP_VERSION || '')
}

export const resolveAdminUrl = (path: string = '/admin/', rawBase: string = ''): string => {
  const envBase = rawBase.trim().replace(/\/+$/, '')
  let cleanPath = path.startsWith('/') ? path : `/${path}`
  if (!envBase && cleanPath === '/') {
    cleanPath = '/admin/'
  }
  return `${envBase}${cleanPath}`
}
