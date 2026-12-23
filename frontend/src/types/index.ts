export interface Subject {
  id: number
  name: string
  code?: string
  question_count?: number
}

export interface Chapter {
  id: number
  name: string
  subject_id?: number
  parent_id?: number | null
  parent_name?: string | null
  question_count?: number
}

export interface KnowledgePoint {
  id: number
  name: string
  subject?: string
  chapter?: string
  parent_chapter?: string | null
  importance: number
  frequency: number
  core_formulas?: string
  summary_notes?: string
  examiner_style?: string
  question_count?: number
  related_questions?: Question[]
}

export interface QuestionPaper {
  id: number
  category_name: string
  sequence: string
}

export interface PaperMeta {
  id: number
  subject_id: number
  category_name: string
  sequence: string
  question_count: number
}

export interface Question {
  id: number
  subject?: Subject | null
  chapter?: Chapter | null
  year?: number | null
  paper?: QuestionPaper | null
  page?: number | null
  question_number?: string
  question_type: string
  question_type_display: string
  score: number
  difficulty: number
  content: string
  options?: Record<string, string>
  sub_questions?: Array<string | { num?: string; number?: string; content?: string; stem?: string; score?: number; answer?: string }>
  answer?: string
  has_answer?: boolean
  analysis?: string
  trap_analysis?: string
  raw_image?: string | null
  image?: string | null
  answer_image?: string | null
  knowledge_points?: KnowledgePoint[]
  truncation_type?: 'NONE' | 'BOTTOM' | 'TOP' | 'BOTH'
  is_truncated?: boolean
  is_truncated_at_bottom?: boolean
  is_truncated_at_top?: boolean
  full_content?: string
  full_options?: Record<string, string>
}

export interface MistakeSource {
  id: number
  name: string
  code?: string
  icon?: string
  badge_color?: string
  description?: string
  subject?: { id: number; name: string } | null
  is_custom?: boolean
  is_mine?: boolean
  mistake_count?: number
  order?: number
}

export interface MistakeRecord {
  id: number
  question?: Question | null
  subject?: Subject | null
  source?: MistakeSource | null
  source_category?: string
  custom_content?: string
  custom_image?: string | null
  custom_answer?: string
  error_reason_type: string
  error_reason_type_display: string
  mastery_level: number
  mastery_level_display: string
  error_count: number
  review_count: number
  last_reviewed_at?: string | null
  next_review_at?: string | null
  week_number?: number
  week_label?: string
  is_this_week?: boolean
  created_date?: string
  is_due_review: boolean
  is_starred: boolean
  is_resolved: boolean
  my_mistake_detail?: string
  takeaway_notes?: string
  knowledge_points: { id: number; name: string }[]
  created_at: string
}

export type PomodoroSubjectKey = string

export interface PomodoroSubjectItem {
  key: string
  name: string
  short_label: string
  color: string
  order: number
  linked_subject_id?: number | null
}

export interface SubjectMinutes {
  key: PomodoroSubjectKey
  label: string
  short_label?: string
  color?: string
  minutes: number
}

export interface StudyDailyLog {
  id: number
  date: string
  title: string
  duration_hours: number
  duration_auto?: boolean
  pomodoro_minutes?: number
  pomodoro_rounds?: number
  pomodoro_by_subject?: SubjectMinutes[]
  content?: string
  efficiency_score?: number
  mood?: string
  mood_display?: string
  subjects?: { id: number; name: string }[]
  subject_ids?: number[]
  completed_tasks?: string
  blockers_and_questions?: string
  tomorrow_plan?: string
  summary_notes?: string
  created_at: string
}

export interface StudyTimeStats {
  total_minutes: number
  study_days: number
  first_date: string | null
  avg_minutes_per_day: number
  today_minutes: number
  week_minutes: number
  pomodoro_minutes: number
  pomodoro_rounds: number
  by_subject: SubjectMinutes[]
  unassigned_minutes: number
}

export interface PomodoroDaySummary {
  date: string
  minutes: number
  rounds: number
  by_subject: SubjectMinutes[]
}

export interface PomodoroSessionPayload {
  client_id: string
  subject: PomodoroSubjectKey
  minutes: number
  ended_at: string
  date: string
}

export interface NoteRelatedMistake {
  id: number
  preview: string
  image?: string | null
  error_reason_type?: string
  error_reason_type_display?: string
  mastery_level?: number
  mastery_level_display?: string
  source_name?: string
  question_id?: number | null
}

export interface SubjectSpark {
  id: number
  title: string
  note_type?: 'ARTICLE' | 'TIP'
  note_type_display?: string
  subject?: { id: number; name: string } | null
  chapter?: { id: number; name: string } | null
  content: string
  image?: string | null
  related_mistakes?: NoteRelatedMistake[]
  mistake_ids?: number[] | string
  created_at: string
  updated_at?: string
  // 兼容旧字段
  spark_type?: string
  spark_type_display?: string
  spark_rating?: number
  status?: string
  status_display?: string
  knowledge_points?: { id: number; name: string }[]
}

export type SubjectNote = SubjectSpark

export interface WeekRoadmapItem {
  week: number
  start_date: string
  end_date: string
  range_display: string
  label: string
  is_current: boolean
  is_past: boolean
}

export interface ExamCountdownData {
  id: number
  title: string
  exam_date_start: string
  exam_date_end: string
  first_week_start: string
  target_score?: string
  slogan?: string
  current_date: string
  days_remaining: number
  days_until_first_week: number
  total_weeks: number
  current_week: number
  current_week_day: number
  current_week_day_name: string
  status: 'upcoming' | 'in_progress' | 'exam_day' | 'completed'
  status_display: string
  current_week_range: string
  progress_percentage: number
  weeks_roadmap: WeekRoadmapItem[]
}

export interface DashboardStats {
  total_questions: number
  total_mistakes: number
  this_week_mistakes?: number
  this_week_due?: number
  due_mistakes: number
  resolved_mistakes: number
  starred_mistakes: number
  total_knowledge_points: number
  total_sparks: number
  total_notes?: number
  countdown?: ExamCountdownData
}


export interface SubjectQuestionTypeMeta {
  id?: number | null
  subject_id?: number | null
  subject_name?: string | null
  code: string
  name: string
  count: number
  order?: number
}

export interface WeekOption {
  week: number
  name: string
  raw_name?: string
  range_display?: string
  is_current?: boolean
  is_past?: boolean
  has_mistakes?: boolean
}

export interface FilterMetaData {
  subjects: Array<{ id: number; name: string; code: string; question_count: number }>
  chapters: Chapter[]
  years: number[]
  papers: PaperMeta[]
  types: SubjectQuestionTypeMeta[]
  error_reasons: Array<{ code: string; name: string }>
  mastery_levels: Array<{ level: number; name: string }>
  source_categories: Array<{ id?: number; code: string; name: string; raw_name?: string; badge_color?: string; is_custom?: boolean }>
  spark_types: Array<{ code: string; name: string }>
  spark_statuses: Array<{ code: string; name: string }>
  moods: Array<{ code: string; name: string }>
  weeks?: WeekOption[]
}

export interface GlobalSearchResultItem {
  id: number
  title: string
  snippet: string
  type: 'question' | 'mistake' | 'knowledge_point' | 'spark'
  url: string
}

export interface GlobalSearchResults {
  questions: GlobalSearchResultItem[]
  mistakes: GlobalSearchResultItem[]
  knowledge_points: GlobalSearchResultItem[]
  sparks: GlobalSearchResultItem[]
}

// 思维导图核心类型定义
export interface MindMapMistakeSummary {
  id: number
  preview: string
  paper_category?: string
  paper_sequence?: string
  mastery_level: number
  is_starred: boolean
  is_resolved: boolean
  error_reason_type: string
  error_reason_type_display: string
  has_image: boolean
}

export type MindMapNodeType = 'subject' | 'chapter' | 'sub_chapter' | 'knowledge_point'

export interface MindMapNode {
  id: string
  db_id: number
  name: string
  type: MindMapNodeType
  code?: string
  importance?: number
  frequency?: number
  mistake_count: number
  unresolved_count: number
  zero_star_count: number
  starred_count: number
  total_subject_mistakes?: number
  mistakes_summary?: MindMapMistakeSummary[]
  children?: MindMapNode[]
  // 前端运行时状态 (如折叠/收起)
  collapsed?: boolean
  _depth?: number
  _x?: number
  _y?: number
  _width?: number
  _height?: number
}

export interface MindMapListItem {
  id: string
  is_system: boolean
  title: string
  subject_id?: number | null
  subject_name?: string
  description?: string
  mistake_count?: number
  is_default?: boolean
  created_at?: string
  updated_at?: string
}

export interface MindMapListResponse {
  system_maps: MindMapListItem[]
  user_maps: MindMapListItem[]
  total_user_maps: number
}

export interface MindMapTreeResponse {
  map_info: {
    id: string
    is_system: boolean
    title: string
    description?: string
    subject_id?: number | null
    subject_name?: string
    updated_at?: string
  }
  subjects: Array<{ id: number; name: string; code?: string }>
  root: any
}

export interface MindMapNodeInfo {
  id: number
  name: string
  type: MindMapNodeType
  importance?: number
  frequency?: number
  core_formulas?: string
  summary_notes?: string
  examiner_style?: string
  chapter_name?: string
  subject_name?: string
  parent_name?: string
}

export interface MindMapNodeDetailResponse {
  node_info: MindMapNodeInfo
  total: number
  unresolved_count: number
  zero_star_count: number
  mistakes: MistakeRecord[]
}

export interface MindMapCandidateMistake extends MindMapMistakeSummary {
  is_linked: boolean
  created_date: string
  knowledge_points: Array<{ id: number; name: string }>
}

export interface AuthUser {
  id: number
  username: string
  email?: string
  is_staff?: boolean
  is_superuser?: boolean
}

export interface AuthStatus {
  success: boolean
  single_user_mode: boolean
  max_users: number
  initialized: boolean
  allow_setup: boolean
}

export interface LoginResponse {
  success: boolean
  message?: string
  user?: AuthUser
  session_id?: string
}

