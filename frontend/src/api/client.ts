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
  LoginResponse,
} from '@/types'
import { resolveAdminUrl } from '@/config/edition'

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

  setupOwner: (payload: { username: string; password: string; confirm_password?: string; email?: string }) =>
    http.post<LoginResponse>('/auth/setup/', payload).then(r => r.data),

  login: (username: string, password: string) => 
    http.post<LoginResponse>('/auth/login/', { username, password }).then(r => r.data),

  register: (payload: { username: string; password: string; confirm_password?: string; email?: string }) => 
    http.post<LoginResponse>('/auth/register/', payload).then(r => r.data),

  logout: () => 
    http.post<{ success: boolean; message?: string }>('/auth/logout/').then(r => r.data),

  getMe: () => 
    http.get<{ success: boolean; authenticated: boolean; user?: AuthUser; session_id?: string }>('/auth/me/').then(r => r.data),

  // 元数据 (学科、章节、年份、题型、错因、掌握度、灵感类型、状态、心态)
  getMeta: () => http.get<FilterMetaData>('/meta/').then(r => r.data),

  // 仪表盘
  getDashboardStats: () => http.get<{
    stats: DashboardStats
    countdown?: ExamCountdownData
    recent_due_mistakes: MistakeRecord[]
    recent_sparks: SubjectSpark[]
    recent_daily_logs: StudyDailyLog[]
  }>('/dashboard/stats/').then(r => r.data),

  // 考研倒计时与当前所属周数
  getCountdown: () => http.get<ExamCountdownData>('/countdown/').then(r => r.data),


  // 真题库。选卷用 subject、paper_category、paper_sequence，不再用年份指定一张卷。
  getQuestions: (params?: Record<string, any>) => http.get<{
    total: number
    page: number
    num_pages: number
    results: Question[]
  }>('/questions/', { params }).then(r => r.data),

  getQuestionDetail: (id: number) => http.get<Question>('/questions/' + id + '/').then(r => r.data),

  // 错题本 (支持 due_today, starred, resolved, mastery, reason, source_category, subject, chapter, search, page, page_size)
  getMistakes: (params?: Record<string, any>) => http.get<{
    total: number
    page: number
    num_pages: number
    results: MistakeRecord[]
  }>('/mistakes/', { params }).then(r => r.data),

  getMistakeDetail: (id: number) => http.get<MistakeRecord>('/mistakes/' + id + '/').then(r => r.data),

  updateMistakeDetail: (id: number, data: Partial<MistakeRecord>) => 
    http.patch<MistakeRecord>('/mistakes/' + id + '/', data).then(r => r.data),

  reviewMistake: (id: number, mastered = true) => 
    http.post<{ success: boolean; mistake: MistakeRecord }>('/mistakes/' + id + '/review/', { mastered }).then(r => r.data),

  toggleMistakeStar: (id: number) => 
    http.post<{ success: boolean; is_starred: boolean }>('/mistakes/' + id + '/toggle-star/').then(r => r.data),

  toggleMistakeResolve: (id: number) => 
    http.post<{ success: boolean; is_resolved: boolean; mastery_level: number }>('/mistakes/' + id + '/toggle-resolve/').then(r => r.data),

  // 知识图谱
  getKnowledgeTree: () => http.get<{ tree: any[] }>('/knowledge-tree/').then(r => r.data),
  getKnowledgePointDetail: (id: number) => http.get<KnowledgePoint>('/knowledge-points/' + id + '/').then(r => r.data),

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

  // 学科笔记 (支持 search, subject, note_type, id)
  getSparks: (params?: Record<string, any>) => http.get<{ results: SubjectSpark[] }>('/sparks/', { params }).then(r => r.data),
  saveSpark: (data: Partial<SubjectSpark> & { mistake_ids?: number[] | string; knowledge_point_ids?: number[] }) => 
    http.post<{ success: boolean; spark: SubjectSpark }>('/sparks/save/', data).then(r => r.data),
  createSpark: (data: Partial<SubjectSpark> & { mistake_ids?: number[] | string; knowledge_point_ids?: number[] }) => 
    http.post<{ success: boolean; spark: SubjectSpark }>('/sparks/save/', data).then(r => r.data),
  deleteSpark: (id: number) =>
    http.post<{ success: boolean; message?: string }>(`/sparks/${id}/delete/`).then(r => r.data),
  getMistakeBrief: (ids: string | number) =>
    http.get<{ results: Array<{ id: number; preview: string; image?: string | null; error_reason_type_display: string; mastery_level: number; source_name: string }> }>('/sparks/mistake-brief/', { params: { ids } }).then(r => r.data),

  // 全局跨模块极速搜索 (q: 搜索关键字)
  globalSearch: (q: string) => http.get<GlobalSearchResults>('/search/global/', { params: { q } }).then(r => r.data),

  // 思维导图与错题脉络 (支持新建、板块增删、考纲大纲、保存与删除)
  getMindMapList: () =>
    http.get<MindMapListResponse>('/mindmap/list/').then(r => r.data),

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
}

export const getAdminUrl = (path: string = '/admin/'): string => {
  const env = (import.meta as { env?: Record<string, string | undefined> }).env
  return resolveAdminUrl(path, env?.VITE_ADMIN_BASE_URL || '')
}

export default http

