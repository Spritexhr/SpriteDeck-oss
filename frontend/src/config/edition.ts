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
