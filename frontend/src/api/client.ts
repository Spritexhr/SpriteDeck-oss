import axios from 'axios'
import type { 
  DashboardStats, 
  ExamCountdownData, 
  Question, 
  MistakeRecord, 
  StudyDailyLog, 
  StudyTimeStats,
  PomodoroSessionPayload,
  PomodoroDaySummary,
  PomodoroSubjectItem,
  SubjectMinutes,
  SubjectSpark, 
  KnowledgePoint, 
  FilterMetaData, 
  GlobalSearchResults,
  MindMapTreeResponse,
  MindMapListResponse,
  MindMapNodeDetailResponse,
  MindMapCandidateMistake,
  AuthUser,
  AuthStatus,
  CaptchaChallengeResponse,
  CaptchaVerifyResponse,
  LoginResponse,
  McpTokenStatusResponse,
  McpTokenRotateResponse,
  McpTokenRevokeResponse,
  Subject,
  Chapter,
  PaperCategoryItem,
  PaperMeta,
  SubjectTagOption,
  CartridgeItem,
  CartridgeInstallSlot,
  CartridgePreviewDetail,
  CartridgeReleaseSummary,
  CartridgeShareCode,
  CartridgeRecipeItem,
  CartridgeVisibility,
  CartridgeExportEstimate,
  CartridgeExportProfile,
  CartridgeImportInspection,
  CartridgeImportMode,
  CartridgeImportCommitResult,
  ScopeMode,
} from '@/types'
import { resolveAdminUrl } from '@/config/edition'
import { openAdminWithSso } from '@/utils/adminSso'
import { GUEST_AUTH_EVENT, isGuestReadonlyError } from '@/utils/guestAccess'
import {
  ARCHIVE_EXTENSION,
  MAX_ARCHIVE_SIZE_BYTES,
  normalizeImportInspection,
  parseContentDispositionFilename,
  planArchiveUpload,
} from '@/utils/cartridgeArchive'

export { resolveAdminUrl }

const TOKEN_KEY = 'knowledge_auth_token'
const USER_KEY = 'knowledge_auth_user'

/** 离页保活用的登录头，与 axios 拦截器保持一致 */
export function buildAuthHeaders(): Record<string, string> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  }
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    headers.Authorization = `Bearer ${token}`
    headers['X-Session-ID'] = token
  }
  return headers
}

const http = axios.create({
  baseURL: '/api/v1',
  timeout: 10000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  }
})

// 请求拦截器：自动注入 Session Token 请求头
http.interceptors.request.use(config => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers['Authorization'] = `Bearer ${token}`
    config.headers['X-Session-ID'] = token
  }
  return config
}, error => {
  return Promise.reject(error)
})

// 响应拦截器：捕获 401 自动跳转登录页
http.interceptors.response.use(
  response => response,
  error => {
    if (error.response && error.response.status === 401) {
      const url = error.config?.url || ''
      if (isGuestReadonlyError(error.response.status, error.response.data)) {
        if (typeof window !== 'undefined') {
          const detail = error.response.data?.detail || ''
          const redirect = window.location.pathname + window.location.search
          window.dispatchEvent(new CustomEvent(GUEST_AUTH_EVENT, { detail: { message: detail, redirect } }))
        }
        return Promise.reject(error)
      }
      // 若非登录、注册、初始化或状态接口本身报错，则清理状态并跳转
      if (
        !url.includes('/auth/login/') &&
        !url.includes('/auth/register/') &&
        !url.includes('/auth/status/') &&
        !url.includes('/auth/setup/') &&
        !url.includes('/auth/me/')
      ) {
        localStorage.removeItem(TOKEN_KEY)
        localStorage.removeItem(USER_KEY)
        if (typeof window !== 'undefined' && !window.location.pathname.startsWith('/login')) {
          const redirect = encodeURIComponent(window.location.pathname + window.location.search)
          window.location.href = `/login?redirect=${redirect}`
        }
      }
    }
    return Promise.reject(error)
  }
)

export const api = {
  // 用户登录、首次初始化与状态查询
  getAuthStatus: () =>
    http.get<AuthStatus>('/auth/status/').then(r => r.data),

  getAuthCaptcha: () =>
    http.get<CaptchaChallengeResponse>('/auth/captcha/').then(r => r.data),

  verifyAuthCaptcha: (payload: {
    challenge_id: string
    offset_x: number
    duration_ms: number
    trail: Array<{ x: number; t: number }>
  }) =>
    http.post<CaptchaVerifyResponse>('/auth/captcha/verify/', payload).then(r => r.data),

  setupOwner: (payload: { username: string; password: string; confirm_password?: string; email?: string }) =>
    http.post<LoginResponse>('/auth/setup/', payload).then(r => r.data),

  login: (username: string, password: string, captcha_token?: string) =>
    http.post<LoginResponse>('/auth/login/', { username, password, captcha_token }).then(r => r.data),

  register: (payload: {
    username: string
    password: string
    confirm_password?: string
    invite_code?: string
    email?: string
    captcha_token?: string
  }) =>
    http.post<LoginResponse>('/auth/register/', payload).then(r => r.data),

  logout: () => 
    http.post<{ success: boolean; message?: string }>('/auth/logout/').then(r => r.data),

  getMe: () => 
    http.get<{ success: boolean; authenticated: boolean; user?: AuthUser; session_id?: string }>('/auth/me/').then(r => r.data),

  createAdminSsoTicket: (next: string = '/admin/') =>
    http.post<{ success: boolean; ticket: string; next: string; expires_in: number }>(
      '/auth/admin-sso-ticket/',
      { next },
    ).then(r => r.data),

  getMcpTokenStatus: () =>
    http.get<McpTokenStatusResponse>('/auth/mcp-token/').then(r => r.data),

  rotateMcpToken: () =>
    http.post<McpTokenRotateResponse>('/auth/mcp-token/').then(r => r.data),

  revokeMcpToken: () =>
    http.delete<McpTokenRevokeResponse>('/auth/mcp-token/').then(r => r.data),

  // 元数据 (学科、章节、年份、题型、错因、掌握度、灵感类型、状态、心态、已插卡带)
  getMeta: (params?: { scope?: ScopeMode; cartridge_id?: number }) =>
    http.get<FilterMetaData>('/meta/', { params }).then(r => r.data),

  // 仪表盘
  getDashboardStats: (params?: { scope?: ScopeMode; cartridge_id?: number }) => http.get<{
    stats: DashboardStats
    countdown?: ExamCountdownData
    recent_due_mistakes: MistakeRecord[]
    recent_sparks: SubjectSpark[]
    recent_daily_logs: StudyDailyLog[]
  }>('/dashboard/stats/', { params }).then(r => r.data),

  // 考研倒计时与当前所属周数
  getCountdown: () => http.get<ExamCountdownData>('/countdown/').then(r => r.data),


  // 真题库。选卷用 subject、paper_category、paper_sequence，不再用年份指定一张卷。
  getQuestions: (params?: Record<string, any>) => http.get<{
    total: number
    page: number
    num_pages: number
    results: Question[]
  }>('/questions/', { params }).then(r => r.data),

  getQuestionDetail: (id: number | string) =>
    http.get<Question>(`/questions/${id}/`).then(r => r.data),

  // 私有 UGC 题目管理（支持 FormData 上传图片）
  createQuestion: (data: FormData | Record<string, any>) =>
    http.post<{ success: boolean; question: Question }>(
      '/questions/manage/',
      data,
      data instanceof FormData ? { headers: { 'Content-Type': 'multipart/form-data' } } : undefined
    ).then(r => r.data),

  updateQuestion: (id: number, data: FormData | Record<string, any>) =>
    http.post<{ success: boolean; question: Question }>(
      `/questions/manage/${id}/`,
      data,
      data instanceof FormData ? { headers: { 'Content-Type': 'multipart/form-data' } } : undefined
    ).then(r => r.data),

  deleteQuestion: (id: number, hardDelete = false) =>
    http.delete<{ success: boolean; message?: string; recycle_batch_id?: number; is_active?: boolean }>(
      `/questions/manage/${id}/`,
      { params: hardDelete ? undefined : { deactivate: 1 } }
    ).then(r => r.data),

  // 私有试卷类别与试卷管理
  listPaperCategories: (params?: { subject_id?: number; subject?: number | string }) =>
    http.get<{ results: PaperCategoryItem[] }>('/paper-categories/', { params }).then(r => r.data),

  createPaperCategory: (data: { name: string; subject_id: number; is_hidden_in_workspace?: boolean }) =>
    http.post<{ success: boolean; category: PaperCategoryItem }>('/paper-categories/', data).then(r => r.data),

  updatePaperCategory: (id: number, data: { name?: string; is_hidden_in_workspace?: boolean }) =>
    http.patch<{ success: boolean; category: PaperCategoryItem }>(`/paper-categories/${id}/`, data).then(r => r.data),

  deletePaperCategory: (id: number) =>
    http.delete<{ success: boolean; message?: string }>(`/paper-categories/${id}/`).then(r => r.data),

  listPapers: (params?: { category_id?: number; subject_id?: number; subject?: number | string }) =>
    http.get<{ results: Array<PaperMeta & { subject_name?: string; created_at?: string; updated_at?: string }> }>('/papers/', { params }).then(r => r.data),

  createPaper: (data: { category_id: number; sequence: string }) =>
    http.post<{ success: boolean; paper: PaperMeta }>('/papers/', data).then(r => r.data),

  updatePaper: (id: number, data: { category_id?: number; sequence?: string }) =>
    http.patch<{ success: boolean; paper: PaperMeta }>(`/papers/${id}/`, data).then(r => r.data),

  deletePaper: (id: number) =>
    http.delete<{ success: boolean; message?: string }>(`/papers/${id}/`).then(r => r.data),

  // 错题本 (支持 due_today, starred, resolved, mastery, reason, source_category, subject, chapter, search, page, page_size)
  getMistakes: (params?: Record<string, any>) => http.get<{
    total: number
    page: number
    num_pages: number
    results: MistakeRecord[]
  }>('/mistakes/', { params }).then(r => r.data),

  createMistakeFromQuestion: (payload: {
    ref_id?: string
    question_id?: number
    cartridge_question_id?: number
    error_reason_type?: string
    my_mistake_detail?: string
    takeaway_notes?: string
    source_id?: number | null
    source_category?: string
    is_starred?: boolean
  }) => http.post<{ success: boolean; mistake: MistakeRecord }>('/mistakes/from-question/', payload).then(r => r.data),

  getMistakeDetail: (id: number) => http.get<MistakeRecord>('/mistakes/' + id + '/').then(r => r.data),

  updateMistakeDetail: (id: number, data: Partial<MistakeRecord>) => 
    http.patch<MistakeRecord>('/mistakes/' + id + '/', data).then(r => r.data),

  reviewMistake: (id: number, mastered = true) => 
    http.post<{ success: boolean; mistake: MistakeRecord }>('/mistakes/' + id + '/review/', { mastered }).then(r => r.data),

  toggleMistakeStar: (id: number) => 
    http.post<{ success: boolean; is_starred: boolean }>('/mistakes/' + id + '/toggle-star/').then(r => r.data),

  toggleMistakeResolve: (id: number) => 
    http.post<{ success: boolean; is_resolved: boolean; mastery_level: number }>('/mistakes/' + id + '/toggle-resolve/').then(r => r.data),

  // 知识图谱与私有课程体系管理 (Subject / Chapter / KnowledgePoint)
  getKnowledgeTree: (params?: { scope?: ScopeMode; cartridge_id?: number }) =>
    http.get<{ tree: any[] }>('/knowledge-tree/', { params }).then(r => r.data),
  getKnowledgePointDetail: (id: number | string) =>
    http.get<KnowledgePoint>(`/knowledge-points/${id}/`).then(r => r.data),

  listSubjects: () =>
    http.get<{ results: Subject[] }>('/subjects/').then(r => r.data),
  createSubject: (data: { name: string; code?: string; description?: string; order?: number }) =>
    http.post<{ success: boolean; subject: Subject }>('/subjects/', data).then(r => r.data),
  updateSubject: (id: number, data: { name?: string; code?: string; description?: string; order?: number }) =>
    http.patch<{ success: boolean; subject: Subject }>(`/subjects/${id}/`, data).then(r => r.data),
  deleteSubject: (id: number) =>
    http.delete<{ success: boolean; message?: string }>(`/subjects/${id}/`).then(r => r.data),

  listChapters: (params?: { subject_id?: number; subject?: number | string }) =>
    http.get<{ results: Array<Chapter & { subject_name?: string }> }>('/chapters/', { params }).then(r => r.data),
  createChapter: (data: { subject_id: number; name: string; parent_id?: number | null; order?: number }) =>
    http.post<{ success: boolean; chapter: Chapter }>('/chapters/', data).then(r => r.data),
  updateChapter: (id: number, data: { name?: string; parent_id?: number | null; order?: number }) =>
    http.patch<{ success: boolean; chapter: Chapter }>(`/chapters/${id}/`, data).then(r => r.data),
  deleteChapter: (id: number) =>
    http.delete<{ success: boolean; message?: string }>(`/chapters/${id}/`).then(r => r.data),

  getKnowledgePoints: (params?: { subject?: number | string; q?: string }) =>
    http.get<{
      total: number
      results: Array<{
        id: number
        name: string
        subject: string
        chapter: string
        importance: number
        frequency: number
      }>
    }>('/knowledge-points/', { params }).then(r => r.data),

  createKnowledgePoint: (data: {
    chapter_id: number
    name: string
    importance?: number
    examiner_style?: string
    core_formulas?: string
    summary_notes?: string
  }) => http.post<{ success: boolean; knowledge_point: KnowledgePoint }>('/knowledge-points/manage/', data).then(r => r.data),
  updateKnowledgePoint: (id: number, data: {
    chapter_id?: number
    name?: string
    importance?: number
    examiner_style?: string
    core_formulas?: string
    summary_notes?: string
  }) => http.patch<{ success: boolean; knowledge_point: KnowledgePoint }>(`/knowledge-points/manage/${id}/`, data).then(r => r.data),
  deleteKnowledgePoint: (id: number) =>
    http.delete<{ success: boolean; message?: string }>(`/knowledge-points/manage/${id}/`).then(r => r.data),

  // 学习日记 (支持 search, mood, subject, month, date, page, page_size)
  getDailyLogs: (params?: Record<string, any>) => http.get<{
    total?: number
    page?: number
    num_pages?: number
    results: StudyDailyLog[]
  }>('/daily-logs/', { params }).then(r => r.data),

  saveDailyLog: (data: Partial<StudyDailyLog> & { subject_ids?: number[] }, signal?: AbortSignal) =>
    http.post<{ success: boolean; log: StudyDailyLog }>('/daily-logs/save/', data, { signal }).then(r => r.data),

  // 考研阶段学习时长累计统计
  getStudyTimeStats: () => http.get<StudyTimeStats>('/daily-logs/stats/').then(r => r.data),

  // 番茄钟生效科目列表 (由 Django Admin 全局或按用户配置)
  getPomodoroSubjects: () =>
    http.get<{
      success: boolean
      is_custom: boolean
      results: PomodoroSubjectItem[]
    }>('/pomodoro/subjects/').then(r => r.data),

  // 番茄钟完成一轮专注后上报 (同一 client_id 幂等)
  recordPomodoroSession: (data: PomodoroSessionPayload) =>
    http.post<{
      success: boolean
      created: boolean
      date: string
      log_id: number
      day_minutes: number
      day_rounds: number
      day_by_subject: SubjectMinutes[]
    }>('/pomodoro/sessions/', data).then(r => r.data),

  // 番茄钟某天完成情况 (date 传浏览器本地日期)
  getPomodoroDay: (date: string) =>
    http.get<PomodoroDaySummary>('/pomodoro/today/', { params: { date } }).then(r => r.data),

  // 学科笔记 (支持 search, subject, note_type, id, kp_id, mistake_id, question_id)
  getSparks: (params?: Record<string, any>) => http.get<{ results: SubjectSpark[] }>('/sparks/', { params }).then(r => r.data),
  saveSpark: (data: Partial<SubjectSpark> & {
    mistake_ids?: number[] | string
    knowledge_point_ids?: Array<number | string>
    question_ids?: Array<number | string> | string
  }) =>
    http.post<{ success: boolean; spark: SubjectSpark }>('/sparks/save/', data).then(r => r.data),
  createSpark: (data: Partial<SubjectSpark> & {
    mistake_ids?: number[] | string
    knowledge_point_ids?: Array<number | string>
    question_ids?: Array<number | string> | string
  }) =>
    http.post<{ success: boolean; spark: SubjectSpark }>('/sparks/save/', data).then(r => r.data),
  deleteSpark: (id: number) =>
    http.post<{ success: boolean; message?: string }>(`/sparks/${id}/delete/`).then(r => r.data),
  getMistakeBrief: (ids: string | number) =>
    http.get<{ results: Array<{ id: number; preview: string; image?: string | null; error_reason_type_display: string; mastery_level: number; source_name: string }> }>('/sparks/mistake-brief/', { params: { ids } }).then(r => r.data),

  // 全局跨模块极速搜索 (q: 搜索关键字)
  globalSearch: (q: string) => http.get<GlobalSearchResults>('/search/global/', { params: { q } }).then(r => r.data),

  // 思维导图与错题脉络 (支持新建、板块增删、考纲大纲、保存与删除)
  getMindMapList: (params?: { scope?: ScopeMode; cartridge_id?: number }) =>
    http.get<MindMapListResponse>('/mindmap/list/', { params }).then(r => r.data),

  createMindMap: (data: {
    title: string
    subject_id?: number | null
    description?: string
    init_mode?: 'blank' | 'from_chapter'
    chapter_id?: number | null
  }) => http.post<{ success: boolean; id: string; title: string; structure_data: any }>('/mindmap/create/', data).then(r => r.data),

  getMindMapTree: (params?: { map_id?: string | number; subject_id?: number | string }) => 
    http.get<MindMapTreeResponse>('/mindmap/tree/', { params }).then(r => r.data),

  saveMindMap: (mapId: string | number, data: { title?: string; description?: string; structure_data?: any }) =>
    http.post<{ success: boolean; id: string; title: string; updated_at: string }>(`/mindmap/${mapId}/save/`, data).then(r => r.data),

  deleteMindMap: (mapId: string | number) =>
    http.post<{ success: boolean; message: string }>(`/mindmap/${mapId}/delete/`).then(r => r.data),

  getMindMapNodeMistakes: (params: {
    node_type: string
    node_id?: number | null
    mistake_ids?: string
    node_name?: string
  }) => http.get<MindMapNodeDetailResponse>('/mindmap/node-mistakes/', { params }).then(r => r.data),

  linkMistakeToKp: (kpId: number, mistakeId: number, action: 'link' | 'unlink' = 'link') =>
    http.post<{ success: boolean; linked: boolean; kp_id: number; mistake_id: number; mistake_count: number }>('/mindmap/link-mistake/', {
      kp_id: kpId,
      mistake_id: mistakeId,
      action,
    }).then(r => r.data),

  getCandidateMistakes: (params?: {
    kp_id?: number | null
    q?: string
    subject_id?: number | null
    current_mistake_ids?: string
  }) => http.get<{ total: number; results: MindMapCandidateMistake[] }>('/mindmap/candidate-mistakes/', { params }).then(r => r.data),

  // ============================================================================
  // 卡带系统 (Cartridges：发版、热插拔、分享口令、复刻)
  // ============================================================================
  getCartridgeStandardTags: () =>
    http.get<{ tags: SubjectTagOption[] }>('/cartridges/standard-tags/').then(r => r.data),

  getMyCartridgeSlots: () =>
    http.get<{
      slots: CartridgeInstallSlot[]
      count: number
      mounted_count: number
      update_count: number
    }>('/cartridges/my-slots/').then(r => r.data),

  getAuthoredCartridges: () =>
    http.get<{ cartridges: CartridgeItem[]; count: number }>('/cartridges/authored/').then(r => r.data),

  getCartridgeCatalog: (params?: { subject_tag?: string; content_type?: string; search?: string }) =>
    http.get<{ cartridges: CartridgeItem[]; count: number }>('/cartridges/catalog/', { params }).then(r => r.data),

  getCartridgeDetail: (identifier: number | string, code?: string) =>
    http.get<{ cartridge: CartridgePreviewDetail }>(`/cartridges/${identifier}/`, {
      params: code ? { code } : undefined,
    }).then(r => r.data),

  createCartridge: (data: {
    title: string
    summary?: string
    subject_tag?: string
    subject_name?: string
    cover_icon?: string
    cover_color?: string
    visibility?: CartridgeVisibility
    allow_fork?: boolean
    recipe_items?: Array<{ item_type: CartridgeRecipeItem['item_type']; object_id: number; sort_order?: number }>
    publish_immediately?: boolean
    version?: string | null
    changelog?: string
  }) => http.post<{
    success: boolean
    cartridge: CartridgeItem
    published_release: CartridgeReleaseSummary | null
  }>('/cartridges/create/', data).then(r => r.data),

  updateCartridge: (id: number, data: {
    title?: string
    summary?: string
    subject_tag?: string
    subject_name?: string
    cover_icon?: string
    cover_color?: string
    visibility?: CartridgeVisibility
    allow_fork?: boolean
    recipe_items?: Array<{ item_type: CartridgeRecipeItem['item_type']; object_id: number; sort_order?: number }>
  }) => http.patch<{ success: boolean; cartridge: CartridgeItem }>(`/cartridges/${id}/update/`, data).then(r => r.data),

  deleteCartridge: (id: number) =>
    http.delete<{ success: boolean; archived: boolean; message: string }>(`/cartridges/${id}/delete/`).then(r => r.data),

  publishCartridge: (id: number, data?: { version?: string | null; changelog?: string }) =>
    http.post<{
      success: boolean
      release: CartridgeReleaseSummary
      cartridge: CartridgeItem
    }>(`/cartridges/${id}/publish/`, data || {}).then(r => r.data),

  getShareCodes: (id: number) =>
    http.get<{ share_codes: CartridgeShareCode[] }>(`/cartridges/${id}/share-codes/`).then(r => r.data),

  createShareCode: (id: number, data?: {
    label?: string
    max_uses?: number | null
    expires_days?: number | null
    expires_at?: string | null
  }) => http.post<{ success: boolean; share_code: CartridgeShareCode }>(`/cartridges/${id}/share-codes/`, data || {}).then(r => r.data),

  revokeShareCode: (codeId: number) =>
    http.post<{ success: boolean; share_code: CartridgeShareCode }>(`/cartridges/share-codes/${codeId}/revoke/`).then(r => r.data),

  redeemShareCode: (code: string, previewOnly = false) =>
    http.post<{
      success: boolean
      preview: boolean
      already_installed: boolean
      created: boolean
      cartridge: CartridgeItem
      slot: CartridgeInstallSlot | null
      share_code: CartridgeShareCode
    }>('/cartridges/redeem/', { code, preview_only: previewOnly }).then(r => r.data),

  installCartridge: (id: number) =>
    http.post<{ success: boolean; created: boolean; slot: CartridgeInstallSlot }>(`/cartridges/${id}/install/`).then(r => r.data),

  toggleCartridgeSlot: (slotId: number, isMounted: boolean) =>
    http.post<{ success: boolean; slot: CartridgeInstallSlot }>(`/cartridges/slots/${slotId}/toggle/`, { is_mounted: isMounted }).then(r => r.data),

  upgradeCartridgeSlot: (slotId: number) =>
    http.post<{ success: boolean; slot: CartridgeInstallSlot }>(`/cartridges/slots/${slotId}/upgrade/`).then(r => r.data),

  deleteCartridgeSlot: (slotId: number) =>
    http.delete<{ success: boolean; message: string }>(`/cartridges/slots/${slotId}/delete/`).then(r => r.data),

  forkCartridgeItem: (itemType: 'note' | 'mindmap' | 'paper', itemId: number) =>
    http.post<{
      success: boolean
      item_type: 'note' | 'mindmap' | 'paper'
      new_id: number
      title?: string
      category_id?: number
      category_name?: string
      sequence?: string
      question_count?: number
      subject_id?: number | null
    }>('/cartridges/fork/', { item_type: itemType, item_id: itemId }).then(r => r.data),

  // ============================================================================
  // .spritedeck 离线包导出 / 导入（>10MB 自动 8MB 分片上传）
  // ============================================================================
  getCartridgeExportEstimate: (cartridgeId: number, releaseId?: number | null) =>
    http.get<CartridgeExportEstimate>(`/cartridges/${cartridgeId}/export-estimate/`, {
      params: releaseId ? { release_id: releaseId } : undefined,
    }).then(r => r.data),

  downloadCartridgeArchive: async (
    cartridgeId: number,
    params?: {
      release_id?: number | null
      profile?: CartridgeExportProfile
      author_label?: string
      fallback_filename?: string
    },
  ): Promise<{ filename: string; checksum: string; profile: string }> => {
    const query: Record<string, string | number> = {}
    if (params?.release_id) query.release_id = params.release_id
    if (params?.profile) query.profile = params.profile
    if (params?.author_label && params.author_label.trim()) {
      query.author_label = params.author_label.trim()
    }

    let response
    try {
      response = await http.get<Blob>(`/cartridges/${cartridgeId}/export/`, {
        params: query,
        responseType: 'blob',
        timeout: 300000,
      })
    } catch (err: any) {
      const data = err?.response?.data
      if (data instanceof Blob) {
        let message = '导出离线包失败'
        try {
          const text = await data.text()
          const parsed = JSON.parse(text)
          if (parsed?.error) message = String(parsed.error)
        } catch {
          // 非 JSON 错误体，保持默认错误文案
        }
        throw new Error(message)
      }
      throw new Error(err?.response?.data?.error || err?.message || '导出离线包失败')
    }

    const headers = response.headers || {}
    const contentDisposition = headers['content-disposition'] as string | undefined
    const checksum = (headers['x-archive-checksum'] as string | undefined) || ''
    const profile = (headers['x-archive-profile'] as string | undefined) || params?.profile || 'full'
    const fallbackName = params?.fallback_filename || `cartridge${ARCHIVE_EXTENSION}`
    const filename = parseContentDispositionFilename(contentDisposition, fallbackName)

    const blob = response.data instanceof Blob
      ? response.data
      : new Blob([response.data], { type: 'application/vnd.spritedeck.cartridge+zip' })
    const objectUrl = URL.createObjectURL(blob)
    try {
      const link = document.createElement('a')
      link.href = objectUrl
      link.download = filename
      link.style.display = 'none'
      document.body.appendChild(link)
      link.click()
      document.body.removeChild(link)
    } finally {
      setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
    }

    return { filename, checksum, profile }
  },

  uploadAndInspectCartridgeArchive: async (
    file: File,
    options?: {
      onProgress?: (p: {
        loaded: number
        total: number
        percent: number
        chunkIndex?: number
        totalChunks?: number
      }) => void
      signal?: AbortSignal
    },
  ): Promise<{
    success: boolean
    staging_token: string
    expires_in_seconds: number
    inspection: CartridgeImportInspection
  }> => {
    if (file.size > MAX_ARCHIVE_SIZE_BYTES) {
      throw new Error('离线包体积超过 500 MB 上限，无法上传')
    }

    const plan = planArchiveUpload(file.size)
    const onProgress = options?.onProgress
    const signal = options?.signal

    if (plan.strategy === 'single') {
      const formData = new FormData()
      formData.append('file', file, file.name)
      const res = await http.post<{
        success: boolean
        staging_token: string
        expires_in_seconds: number
        inspection: CartridgeImportInspection
      }>('/cartridges/import/inspect/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 180000,
        signal,
        onUploadProgress: (evt) => {
          if (!onProgress) return
          const total = evt.total || file.size || 1
          const loaded = Math.min(evt.loaded, total)
          onProgress({
            loaded,
            total,
            percent: Math.min(100, Math.round((loaded / total) * 100)),
          })
        },
      })
      return {
        ...res.data,
        inspection: normalizeImportInspection<CartridgeImportInspection>(res.data.inspection),
      }
    }

    // >10MB 自动分片上传：init -> 8MB chunk 循环 -> complete
    let stagingToken = ''
    try {
      const initRes = await http.post<{
        success: boolean
        staging_token: string
        chunk_size: number
        expires_in_seconds: number
      }>(
        '/cartridges/import/upload/init/',
        {
          filename: file.name,
          total_size: file.size,
          total_chunks: plan.totalChunks,
        },
        { signal, timeout: 60000 },
      )
      stagingToken = initRes.data.staging_token

      const serverChunkSize = initRes.data.chunk_size
      if (
        serverChunkSize &&
        serverChunkSize > 0 &&
        Math.ceil(file.size / serverChunkSize) !== plan.totalChunks
      ) {
        throw new Error('服务端分片大小配置与上传计划不一致，请刷新后重试')
      }

      let uploadedBytes = 0
      for (const range of plan.ranges) {
        if (signal?.aborted) {
          throw new DOMException('上传已取消', 'AbortError')
        }
        const blob = file.slice(range.start, range.end)
        const chunkForm = new FormData()
        chunkForm.append('chunk', blob, `${file.name}.part${range.index}`)
        chunkForm.append('chunk_index', String(range.index))

        const chunkBytes = range.end - range.start
        await http.post<{
          success: boolean
          chunk_index: number
          received_bytes: number
        }>(`/cartridges/import/upload/${stagingToken}/chunk/`, chunkForm, {
          headers: { 'Content-Type': 'multipart/form-data' },
          timeout: 180000,
          signal,
          onUploadProgress: (evt) => {
            if (!onProgress) return
            const currentChunkLoaded = Math.min(evt.loaded, chunkBytes)
            const totalLoaded = Math.min(uploadedBytes + currentChunkLoaded, file.size)
            onProgress({
              loaded: totalLoaded,
              total: file.size,
              percent: file.size > 0 ? Math.min(99, Math.round((totalLoaded / file.size) * 100)) : 100,
              chunkIndex: range.index + 1,
              totalChunks: plan.totalChunks,
            })
          },
        })

        uploadedBytes += chunkBytes
        if (onProgress) {
          onProgress({
            loaded: uploadedBytes,
            total: file.size,
            percent: file.size > 0 ? Math.min(99, Math.round((uploadedBytes / file.size) * 100)) : 100,
            chunkIndex: range.index + 1,
            totalChunks: plan.totalChunks,
          })
        }
      }

      const completeRes = await http.post<{
        success: boolean
        staging_token: string
        expires_in_seconds: number
        inspection: CartridgeImportInspection
      }>(`/cartridges/import/upload/${stagingToken}/complete/`, {}, {
        timeout: 300000,
        signal,
      })

      if (onProgress) {
        onProgress({
          loaded: file.size,
          total: file.size,
          percent: 100,
          chunkIndex: plan.totalChunks,
          totalChunks: plan.totalChunks,
        })
      }
      return {
        ...completeRes.data,
        inspection: normalizeImportInspection<CartridgeImportInspection>(completeRes.data.inspection),
      }
    } catch (err) {
      if (stagingToken) {
        await api.cancelCartridgeImport(stagingToken).catch(() => {})
      }
      throw err
    }
  },

  commitCartridgeImport: (data: {
    staging_token: string
    mode: CartridgeImportMode
    auto_mount?: boolean
  }) =>
    http.post<CartridgeImportCommitResult>('/cartridges/import/commit/', data, {
      timeout: 300000,
    }).then(r => r.data),

  cancelCartridgeImport: (stagingToken: string) =>
    http.delete<{ success: boolean }>(`/cartridges/import/upload/${stagingToken}/`, {
      timeout: 30000,
    }).then(r => r.data),
}

export const getAdminUrl = (path: string = '/admin/'): string => {
  const env = (import.meta as { env?: Record<string, string | undefined> }).env
  return resolveAdminUrl(path, env?.VITE_ADMIN_BASE_URL || '')
}

export const openAdminPage = (
  nextPath: string = '/admin/',
  onError?: (message: string) => void,
): Promise<boolean> => {
  const env = (import.meta as { env?: Record<string, string | undefined> }).env
  return openAdminWithSso(nextPath, {
    adminBaseUrl: env?.VITE_ADMIN_BASE_URL || '',
    requestTicket: async (target) => {
      const res = await api.createAdminSsoTicket(target)
      return res.ticket
    },
    onError: onError || (() => {}),
  })
}

export default http

