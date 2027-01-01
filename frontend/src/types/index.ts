export interface SourceMeta {
  kind: 'personal' | 'cartridge'
  is_readonly: boolean
  cartridge_id?: number | null
  cartridge_uid?: string
  cartridge_title?: string
  cover_icon?: string
  cover_color?: string
  release_id?: number | null
  version?: string
  subject_tag?: string
  author_username?: string
  allow_fork?: boolean
}

export interface SubjectTagOption {
  code: string
  name: string
  icon?: string
}

export type CartridgeVisibility = 'PRIVATE' | 'UNLISTED' | 'PUBLIC'

export type CartridgeOriginType = 'AUTHORED' | 'IMPORTED'

export type CartridgeExportProfile = 'full' | 'light'

export type CartridgeImportMode = 'mount_cartridge' | 'import_personal'

export type CartridgeRecipeItemType = 'PAPER_CATEGORY' | 'PAPER' | 'NOTE' | 'MINDMAP'

export type ScopeMode = 'all' | 'personal' | 'cartridge'

export interface CartridgeStats {
  papers_count?: number
  questions_count?: number
  chapters_count?: number
  knowledge_points_count?: number
  notes_count?: number
  mindmaps_count?: number
  media_count?: number
  media_total_bytes?: number
  [key: string]: number | undefined
}

export interface CartridgeRecipeItem {
  id?: number
  item_type: CartridgeRecipeItemType
  object_id: number
  sort_order?: number
  label?: string
  exists?: boolean
}

export interface CartridgeReleaseSummary {
  id: number
  uid: string
  version: string
  changelog: string
  schema_version?: number | string
  stats: CartridgeStats
  checksum_sha256?: string
  created_at?: string | null
  manifest?: Record<string, any>
}

export interface CartridgeShareCode {
  id: number
  cartridge_id: number
  code: string
  label: string
  max_uses?: number | null
  used_count: number
  expires_at?: string | null
  is_revoked: boolean
  is_expired?: boolean
  is_exhausted?: boolean
  is_active: boolean
  created_at?: string | null
}

export interface CartridgeItem {
  id: number
  uid: string
  title: string
  summary: string
  subject_tag: string
  subject_name: string
  cover_icon: string
  cover_color: string
  visibility: CartridgeVisibility
  allow_fork: boolean
  author_id?: number
  author_username: string
  is_owner?: boolean
  origin_type?: CartridgeOriginType
  origin_uid?: string | null
  origin_author_label?: string
  can_export?: boolean
  install_count: number
  is_archived?: boolean
  latest_release?: CartridgeReleaseSummary | null
  latest_version?: string | null
  stats: CartridgeStats
  is_installed?: boolean
  is_mounted?: boolean
  installed_slot_id?: number | null
  installed_version?: string | null
  needs_publish?: boolean
  recipe_items?: CartridgeRecipeItem[]
  share_codes?: CartridgeShareCode[]
  releases?: CartridgeReleaseSummary[]
  created_at?: string | null
  updated_at?: string | null
}

export interface CartridgeInstallSlot {
  slot_id: number
  cartridge_id: number
  cartridge_uid: string
  title: string
  summary: string
  subject_tag: string
  subject_name: string
  cover_icon: string
  cover_color: string
  visibility: CartridgeVisibility
  allow_fork: boolean
  is_archived?: boolean
  author_username: string
  origin_type?: CartridgeOriginType
  origin_uid?: string | null
  origin_author_label?: string
  can_export?: boolean
  is_mounted: boolean
  installed_release_id?: number | null
  installed_version: string
  stats: CartridgeStats
  has_update: boolean
  latest_release_id?: number | null
  latest_version: string
  latest_changelog: string
  installed_at?: string | null
  updated_at?: string | null
}

export interface CartridgePreviewPaper {
  id: number
  source_uid?: string
  category_name: string
  sequence: string
  question_count: number
}

export interface CartridgePreviewNote {
  id: number
  source_uid?: string
  title: string
  note_type?: string
  spark_type?: string
}

export interface CartridgePreviewMindMap {
  id: number
  source_uid?: string
  title: string
  description?: string
}

export interface CartridgePreviewDetail extends CartridgeItem {
  preview?: {
    release_id?: number | null
    version?: string | null
    papers: CartridgePreviewPaper[]
    notes: CartridgePreviewNote[]
    mindmaps: CartridgePreviewMindMap[]
  }
  next_version_suggestion?: string | null
}

export interface CartridgeExportReleaseOption {
  id: number
  version: string
  created_at?: string | null
  stats: CartridgeStats
}

export interface CartridgeExportProfileEstimate {
  media_count: number
  media_bytes: number
  estimated_bytes: number
}

export interface CartridgeExportEstimate {
  cartridge_id: number
  title: string
  releases: CartridgeExportReleaseOption[]
  estimate: {
    release_id: number
    version: string
    stats: CartridgeStats
    full: CartridgeExportProfileEstimate
    light: CartridgeExportProfileEstimate
    raw_images: {
      count: number
      bytes: number
    }
  }
}

export interface CartridgeImportInspection {
  valid?: boolean
  schema?: string
  format?: string
  export_profile: CartridgeExportProfile
  include_raw_images: boolean
  cartridge_uid: string
  release_uid: string
  version: string
  title: string
  summary?: string
  subject_tag?: string
  subject_name?: string
  cover_icon?: string
  cover_color?: string
  allow_fork: boolean
  author?: string
  changelog?: string
  created_at?: string | null
  stats: CartridgeStats
  media_count?: number
  media_total_bytes?: number
  archive_checksum_sha256: string
  existing_status: 'new' | 'upgrade' | 'duplicate_version'
  existing_cartridge_id?: number | null
  existing_version?: string | null
  existing_slot_id?: number | null
  can_import_personal: boolean
  personal_import_disabled_reason?: string | null
  preview?: {
    papers: Array<{ uid?: string; category_name: string; sequence: string; question_count?: number }>
    notes: Array<{ uid?: string; title: string; note_type?: string; spark_type?: string }>
    mindmaps: Array<{ uid?: string; title: string; description?: string }>
  }
  [key: string]: any
}

export interface CartridgeImportCommitResult {
  success: boolean
  mode: CartridgeImportMode
  action?: 'installed' | 'upgraded' | 'already_exists'
  idempotent?: boolean
  slot?: CartridgeInstallSlot | null
  cartridge?: CartridgeItem | null
  stats?: CartridgeStats
  subject_id?: number
  subject_name?: string
  created?: Record<string, number>
  skipped_duplicates?: Record<string, number>
}

export interface Subject {
  id: number
  name: string
  code?: string
  owner_id?: number | null
  uid?: string
  subject_tag?: string
  is_readonly?: boolean
  source_meta?: SourceMeta
  question_count?: number
  description?: string
  order?: number
}

export interface Chapter {
  id: number
  name: string
  subject_id?: number
  parent_id?: number | null
  parent_name?: string | null
  question_count?: number
  order?: number
}

export interface KnowledgePoint {
  id: number | string
  ref_id?: string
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
  is_readonly?: boolean
  source_meta?: SourceMeta
}

export interface QuestionPaper {
  id: number
  category_name: string
  sequence: string
}

export interface PaperMeta {
  id: number
  subject_id: number
  category_id?: number
  category_name: string
  sequence: string
  question_count: number
  is_hidden_in_workspace?: boolean
  is_readonly?: boolean
  source_meta?: SourceMeta
}

export interface PaperCategoryItem {
  id: number
  uid?: string
  name: string
  subject_id: number
  subject_name?: string
  is_hidden_in_workspace: boolean
  paper_count: number
  question_count: number
  created_at?: string
  updated_at?: string
}

export interface Question {
  id: number | string
  ref_id?: string
  uid?: string
  cartridge_question_id?: number | null
  is_readonly?: boolean
  source_meta?: SourceMeta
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
  from_cartridge?: {
    cartridge_id?: number
    cartridge_title?: string
    version?: string
    subject_tag?: string
    subject_name?: string
    author_username?: string
    cover_icon?: string
    cover_color?: string
  } | null
  is_snapshot_backed?: boolean
  cartridge_question?: number | null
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

export interface NoteRelatedQuestion {
  id: number | string
  is_readonly?: boolean
  is_installed?: boolean
  paper_label?: string
  question_number?: string
  question_type_display?: string
  preview: string
  image?: string | null
  subject_name?: string
  year?: number | null
}

export interface NoteRelatedKnowledgePoint {
  id: number | string
  name: string
  subject_id?: number | null
  subject_name?: string
  chapter_name?: string
}

export interface SubjectSpark {
  id: number | string
  ref_id?: string
  uid?: string
  is_readonly?: boolean
  source_meta?: SourceMeta
  title: string
  note_type?: 'ARTICLE' | 'TIP'
  note_type_display?: string
  subject?: { id: number; name: string } | null
  chapter?: { id: number; name: string } | null
  content: string
  image?: string | null
  related_mistakes?: NoteRelatedMistake[]
  mistake_ids?: number[] | string
  related_questions?: NoteRelatedQuestion[]
  question_ids?: Array<number | string>
  created_at: string
  updated_at?: string
  // 兼容旧字段
  spark_type?: string
  spark_type_display?: string
  spark_rating?: number
  status?: string
  status_display?: string
  knowledge_points?: NoteRelatedKnowledgePoint[]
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
  mounted_cartridges_count?: number
  pending_updates_count?: number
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
  subjects: Array<{
    id: number | string
    name: string
    code: string
    subject_tag?: string
    subject_name?: string
    question_count: number
    is_readonly?: boolean
    cartridge_id?: number
  }>
  chapters: Array<{
    id: number | string
    name: string
    subject_id?: number | string
    parent_id?: number | string | null
    parent_name?: string | null
    question_count?: number
    is_readonly?: boolean
  }>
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
  mounted_cartridges?: Array<{
    id: number
    uid: string
    title: string
    subject_tag: string
    subject_name: string
    version: string
    latest_version: string
    cover_icon: string
    cover_color: string
    allow_fork: boolean
    has_update: boolean
    author_username: string
  }>
  subject_tags?: SubjectTagOption[]
}

export interface GlobalSearchResultItem {
  id: number | string
  title: string
  snippet: string
  type: 'question' | 'mistake' | 'knowledge_point' | 'spark'
  is_readonly?: boolean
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
  read_only?: boolean
  source_meta?: SourceMeta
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
  cartridge_maps?: MindMapListItem[]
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
  guest_preview_enabled?: boolean
  registration_enabled?: boolean
  registration_requires_invite?: boolean
  captcha_enabled?: boolean
}

export interface CaptchaChallengeResponse {
  success: boolean
  challenge_id: string
  bg_image: string
  piece_image: string
  width: number
  height: number
  piece_width: number
  expires_in: number
}

export interface CaptchaVerifyResponse {
  success: boolean
  captcha_token?: string
  expires_in?: number
  code?: string
  message?: string
  refresh_required?: boolean
}

export interface LoginResponse {
  success: boolean
  message?: string
  user?: AuthUser
  session_id?: string
}

export interface McpTokenStatusResponse {
  success: boolean
  mcp_url: string
  has_token: boolean
  token_prefix: string
  created_at: string | null
  rotated_at: string | null
  last_used_at: string | null
}

export interface McpTokenRotateResponse extends McpTokenStatusResponse {
  token: string
  message?: string
}

export interface McpTokenRevokeResponse extends McpTokenStatusResponse {
  revoked: boolean
  message?: string
}

