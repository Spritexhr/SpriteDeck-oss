<template>
  <div class="max-w-5xl mx-auto space-y-6">
    <!-- 顶部双卡并排：完整番茄钟 + 考研阶段累计学习统计 -->
    <div class="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
      <div class="lg:col-span-6">
        <PomodoroWorkbench />
      </div>

      <div class="lg:col-span-6">
        <GlassCard v-if="stats" padding="md" class="h-full flex flex-col justify-between gap-4">
          <div class="space-y-4">
            <div>
              <p class="text-xs font-semibold text-apple-gray-500 tracking-wide">考研阶段累计学习</p>
              <p class="mt-1.5 flex items-baseline gap-1.5">
                <span class="text-4xl sm:text-5xl font-bold font-mono tracking-tight text-apple-gray-900 tabular-nums">
                  {{ toHours(stats.total_minutes) }}
                </span>
                <span class="text-sm font-semibold text-apple-gray-600">小时</span>
              </p>
              <p class="mt-1.5 text-xs text-apple-gray-500">
                <template v-if="stats.first_date">
                  自 {{ stats.first_date }} 起 · 学习 {{ stats.study_days }} 天 · 日均 {{ toHours(stats.avg_minutes_per_day) }} 小时
                </template>
                <template v-else>还没有学习时长记录，完成一轮番茄钟后会自动开始统计</template>
              </p>
            </div>

            <dl class="grid grid-cols-3 gap-2.5 text-center">
              <div class="px-2.5 py-2.5 rounded-xl bg-black/[0.03]">
                <dt class="text-[11px] text-apple-gray-500">今日</dt>
                <dd class="text-base font-bold font-mono text-apple-gray-900 tabular-nums mt-0.5">{{ toHours(stats.today_minutes) }}h</dd>
              </div>
              <div class="px-2.5 py-2.5 rounded-xl bg-black/[0.03]">
                <dt class="text-[11px] text-apple-gray-500">本周</dt>
                <dd class="text-base font-bold font-mono text-apple-gray-900 tabular-nums mt-0.5">{{ toHours(stats.week_minutes) }}h</dd>
              </div>
              <div class="px-2.5 py-2.5 rounded-xl bg-black/[0.03]">
                <dt class="text-[11px] text-apple-gray-500">番茄钟</dt>
                <dd class="text-base font-bold font-mono text-apple-gray-900 tabular-nums mt-0.5">{{ stats.pomodoro_rounds }} 轮</dd>
              </div>
            </dl>
          </div>

          <div v-if="stageSegments.length" class="space-y-2 pt-1">
            <div class="flex h-2.5 rounded-full overflow-hidden bg-black/[0.05]" aria-hidden="true">
              <div
                v-for="seg in stageSegments"
                :key="seg.key"
                :class="seg.color"
                :style="{ width: `${seg.percent}%` }"
              />
            </div>
            <ul class="flex flex-wrap gap-x-3.5 gap-y-1.5 text-xs">
              <li v-for="seg in stageSegments" :key="seg.key" class="flex items-center gap-1.5">
                <span class="w-2 h-2 rounded-full shrink-0" :class="seg.color"></span>
                <span class="font-medium text-apple-gray-700">{{ seg.label }}</span>
                <span class="font-mono text-apple-gray-500 tabular-nums">{{ toHours(seg.minutes) }}h</span>
              </li>
            </ul>
          </div>
        </GlassCard>
        <div v-else class="h-full min-h-[260px] rounded-2xl glass-card animate-pulse"></div>
      </div>
    </div>

    <!-- 极简日常记编辑卡片 -->
    <div ref="editorCardRef">
      <GlassCard padding="md" class="space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3 border-b border-black/[0.05] pb-3">
          <div class="flex flex-wrap items-center gap-2.5">
            <span class="w-2.5 h-2.5 rounded-full bg-apple-blue shrink-0"></span>
            <h2 class="text-base font-bold text-apple-gray-900 tracking-tight">
              {{ isToday ? '今日日常记录' : '指定日期记录' }}
            </h2>
            <!-- 日期选择与快捷切换 -->
            <div class="flex items-center gap-2">
              <input
                :value="draftDate"
                @change="onDatePicked"
                type="date"
                class="h-8 px-2.5 text-xs font-mono rounded-lg bg-black/[0.04] border border-black/[0.08] text-apple-gray-800 focus:outline-none focus:bg-white focus:border-apple-blue focus:ring-2 focus:ring-apple-blue/15 transition-all"
              />
              <button
                v-if="!isToday"
                @click="selectToday"
                type="button"
                class="px-2.5 py-1 rounded-lg bg-apple-blue/10 hover:bg-apple-blue/20 text-apple-blue text-xs font-semibold transition-colors spring-press cursor-pointer"
              >
                切回今天
              </button>
            </div>
          </div>

          <!-- 保存状态与轻量提示（自原重复页头迁入此处） -->
          <div class="flex items-center gap-2 ml-auto shrink-0">
            <transition
              enter-active-class="transition duration-200 ease-out"
              enter-from-class="opacity-0 translate-y-1"
              enter-to-class="opacity-100 translate-y-0"
              leave-active-class="transition duration-150 ease-in"
              leave-from-class="opacity-100"
              leave-to-class="opacity-0"
            >
              <div
                v-if="toastMessage"
                class="px-3 py-1 rounded-full text-xs font-semibold shadow-xs flex items-center gap-1.5"
                :class="toastType === 'success' ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-rose-50 text-rose-700 border border-rose-200'"
              >
                <span>{{ toastType === 'success' ? '✓' : '✕' }}</span>
                <span>{{ toastMessage }}</span>
              </div>
            </transition>

            <button
              v-if="saveState === 'error'"
              type="button"
              class="px-3 py-1 rounded-full text-xs font-semibold bg-rose-50 text-rose-700 border border-rose-200 spring-press"
              @click="flushSave"
            >
              保存失败，重试
            </button>
            <span
              v-else-if="saveState === 'saving'"
              class="px-3 py-1 rounded-full text-xs font-semibold bg-black/[0.04] text-apple-gray-600"
            >
              保存中
            </span>
            <span
              v-else-if="saveState === 'saved'"
              class="px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200"
            >
              已保存
            </span>
          </div>
        </div>

        <!-- 紧凑当日番茄钟累计条 -->
        <div class="bg-black/[0.025] px-3.5 py-2.5 rounded-xl border border-black/[0.04] flex flex-wrap items-center justify-between gap-2 text-xs">
          <div class="flex items-center gap-2">
            <span class="font-semibold text-apple-gray-700">有效学习时间</span>
            <span class="font-mono font-bold text-sm text-apple-gray-900 tabular-nums">
              {{ toHours(dayPomodoro.minutes) }}h
            </span>
            <span
              class="text-[10px] font-semibold text-apple-red bg-apple-red/10 px-2 py-0.5 rounded-full"
              title="时长只随番茄钟累计，不能手填"
            >
              番茄钟自动统计
            </span>
          </div>

          <div class="flex flex-wrap items-center gap-1.5">
            <template v-if="dayPomodoro.minutes > 0">
              <span class="text-apple-gray-500">{{ dayPomodoro.rounds }} 轮：</span>
              <span
                v-for="item in dayPomodoro.by_subject"
                :key="item.key"
                class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-white border border-black/[0.06] text-apple-gray-700"
              >
                <span class="w-1.5 h-1.5 rounded-full" :class="resolveSubjectColorClass(item.key, item.color)"></span>
                {{ item.label }}
                <span class="font-mono tabular-nums">{{ formatShort(item.minutes) }}</span>
              </span>
            </template>
            <span v-else class="text-apple-gray-400">
              完成一轮番茄钟后自动记到这里
            </span>
          </div>
        </div>

        <!-- 核心唯一大文本框 (自由随笔与心得记录) -->
        <div class="space-y-2">
          <div class="flex items-center justify-between">
            <label class="block text-xs sm:text-sm font-semibold text-apple-gray-800">
              今日随笔与学习记录
            </label>
            <span class="text-xs text-apple-gray-400 font-mono">
              {{ form.content ? form.content.length : 0 }} 字
            </span>
          </div>
          <textarea
            ref="contentInputRef"
            v-model="form.content"
            :readonly="!logsReady || switchingDate"
            @blur="onContentBlur"
            rows="10"
            placeholder="记录今天学了什么、心得感想、遇到的问题或任何想写的内容..."
            class="w-full p-4 rounded-xl bg-black/[0.02] border border-black/[0.08] text-sm text-apple-gray-900 placeholder:text-apple-gray-400 focus:outline-none focus:bg-white focus:border-apple-blue/50 focus:ring-2 focus:ring-apple-blue/15 leading-relaxed transition-all resize-y"
          ></textarea>
        </div>
      </GlassCard>
    </div>

    <!-- 历史日记时间线与检索 -->
    <div class="space-y-4 pt-2">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-1">
        <h3 class="text-base font-bold text-apple-gray-900 tracking-tight flex items-center gap-2">
          <span class="w-2 h-2 rounded-full bg-apple-indigo"></span>
          <span>历史日常记回顾</span>
          <span class="text-xs font-normal text-apple-gray-500 font-mono">({{ historyTotal }} 篇)</span>
        </h3>

        <!-- 关键词搜索 -->
          <div class="relative w-full sm:w-64">
            <input
              v-model="filters.search"
              @input="scheduleSearch"
              type="text"
              placeholder="搜索日常记内容..."
              class="apple-input apple-input-search text-xs sm:text-sm"
            />
            <svg class="w-3.5 h-3.5 text-apple-gray-400 absolute left-3 top-2.5 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
            </svg>
          <button
            v-if="filters.search"
            type="button"
            @click="clearSearch"
            class="absolute right-2 top-2 text-apple-gray-400 hover:text-apple-gray-600 text-xs p-0.5 spring-press cursor-pointer"
          >
            ✕
          </button>
        </div>
      </div>

      <div v-if="historyLogs.length === 0" class="p-12 text-center rounded-2xl glass-card text-xs sm:text-sm text-apple-gray-500">
        未找到符合条件的学习记录
      </div>

      <div v-else class="space-y-3.5">
        <GlassCard
          v-for="log in historyLogs"
          :key="log.id"
          padding="md"
          class="space-y-3 transition-all"
          :class="log.date === draftDate ? 'ring-2 ring-apple-blue/40' : ''"
        >
          <div class="flex items-center justify-between gap-2 border-b border-black/[0.05] pb-2.5">
            <div class="flex items-center gap-2.5 min-w-0">
              <BadgeTag variant="year">{{ log.date }}</BadgeTag>
              <span class="text-xs sm:text-sm text-apple-gray-700 font-semibold font-mono">
                学习 {{ historyHoursDisplay(log).primary }}h
              </span>
              <span
                v-if="historyHoursDisplay(log).badge"
                class="text-[10px] font-semibold px-1.5 py-0.5 rounded-full"
                :class="historyHoursDisplay(log).badgeVariant === 'pomo'
                  ? 'text-apple-red bg-apple-red/10'
                  : 'text-apple-gray-600 bg-black/[0.06]'"
              >
                {{ historyHoursDisplay(log).badge }}
              </span>
              <span v-if="log.title && !log.title.includes('学习日常记')" class="text-xs text-apple-gray-500 truncate max-w-xs hidden sm:inline">
                {{ log.title }}
              </span>
            </div>

            <button
              type="button"
              @click.stop="loadLogToForm(log)"
              class="apple-btn-secondary px-2.5 py-1 text-xs font-semibold text-apple-blue shrink-0"
              title="载入到上方编辑框修改"
            >
              编辑此篇
            </button>
          </div>

          <div v-if="log.pomodoro_by_subject?.length" class="flex flex-wrap items-center gap-1.5 text-[11px]">
            <span class="text-apple-gray-400">番茄钟 {{ log.pomodoro_rounds }} 轮</span>
            <span
              v-for="item in log.pomodoro_by_subject"
              :key="item.key"
              class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-black/[0.03] text-apple-gray-700"
            >
              <span class="w-1.5 h-1.5 rounded-full" :class="resolveSubjectColorClass(item.key, item.color)"></span>
              {{ item.label }}
              <span class="font-mono tabular-nums">{{ formatShort(item.minutes) }}</span>
            </span>
          </div>

          <!-- 正文随笔展示 -->
          <div class="text-xs sm:text-sm text-apple-gray-800 leading-relaxed bg-black/[0.02] p-3.5 rounded-xl border border-black/[0.04] whitespace-pre-wrap">
            <FormulaRenderer :content="getLogContent(log)" />
          </div>
        </GlassCard>

        <div v-if="historyPage < historyNumPages" class="flex justify-center pt-1">
          <button
            type="button"
            class="apple-btn-secondary text-xs disabled:opacity-50"
            :disabled="loadingMore"
            @click="loadMore"
          >
            {{ loadingMore ? '加载中...' : '加载更多' }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted, onUnmounted, nextTick } from 'vue'
import { api, buildAuthHeaders } from '@/api/client'
import type { StudyDailyLog, StudyTimeStats, SubjectMinutes } from '@/types'
import { resolveSubjectColorClass } from '@/utils/pomodoroSubjects'
import GlassCard from '@/components/common/GlassCard.vue'
import BadgeTag from '@/components/common/BadgeTag.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import PomodoroWorkbench from '@/components/daily-log/PomodoroWorkbench.vue'

// 本地安全日期格式化 (避免 UTC 时区偏移)
function getLocalDateString(d: Date = new Date()): string {
  const year = d.getFullYear()
  const month = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const PAGE_SIZE = 30
const AUTOSAVE_MS = 800
const SEARCH_MS = 300
const todayStr = getLocalDateString()

const logsReady = ref(false)
const switchingDate = ref(false)
const loadingMore = ref(false)
const historyLogs = ref<StudyDailyLog[]>([])
const historyTotal = ref(0)
const historyPage = ref(1)
const historyNumPages = ref(1)
const currentLogId = ref<number | null>(null)
const editorCardRef = ref<HTMLElement | null>(null)
const contentInputRef = ref<HTMLTextAreaElement | null>(null)
const draftDate = ref(todayStr)

// 已成功落库的正文。键是日期，值是当时提交的原文，避免慢请求把后打的字盖回去。
const committed = new Map<string, string>()
const commitTick = ref(0)

const inFlightDate = ref<string | null>(null)
const errorDate = ref<string | null>(null)
const errorContent = ref('')

// Toast 状态
const toastMessage = ref('')
const toastType = ref<'success' | 'error'>('success')
let toastTimer: ReturnType<typeof setTimeout> | null = null
let saveTimer: ReturnType<typeof setTimeout> | null = null
let searchTimer: ReturnType<typeof setTimeout> | null = null
let listRequestId = 0
let saveQueue: Promise<void> = Promise.resolve()
let saveAbort: AbortController | null = null
let dateJob: Promise<void> = Promise.resolve()

function showToast(msg: string, type: 'success' | 'error' = 'success') {
  toastMessage.value = msg
  toastType.value = type
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toastMessage.value = ''
  }, 3000)
}

const filters = reactive({
  search: '',
})

const form = reactive({
  date: todayStr,
  content: '',
})

const isToday = computed(() => draftDate.value === todayStr)

interface DayPomodoro {
  minutes: number
  rounds: number
  by_subject: SubjectMinutes[]
}

const POMODORO_RECORDED_EVENT = 'kdb:pomodoro-recorded'
const EMPTY_DAY: DayPomodoro = { minutes: 0, rounds: 0, by_subject: [] }
const stats = ref<StudyTimeStats | null>(null)
const dayPomodoro = ref<DayPomodoro>({ ...EMPTY_DAY, by_subject: [] })

function toHours(minutes: number): string {
  return (minutes / 60).toFixed(1)
}

function formatShort(minutes: number): string {
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  if (!h) return `${m}m`
  return m ? `${h}h${m}m` : `${h}h`
}

function pomodoroOf(log: StudyDailyLog): DayPomodoro {
  return {
    minutes: log.pomodoro_minutes ?? 0,
    rounds: log.pomodoro_rounds ?? 0,
    by_subject: log.pomodoro_by_subject ?? [],
  }
}

/** 历史卡片时长展示：避免同时出现 “学习 0.0h” 和 “手填 6.0h” */
function historyHoursDisplay(log: StudyDailyLog): {
  primary: string
  badge: string
  badgeVariant: 'pomo' | 'manual'
} {
  const pomoMins = log.pomodoro_minutes ?? 0
  const manual = manualHoursText(log)
  if (pomoMins > 0) {
    if (log.duration_auto) {
      return { primary: toHours(pomoMins), badge: '番茄钟', badgeVariant: 'pomo' }
    }
    return {
      primary: toHours(pomoMins),
      badge: manual ? `手填 ${manual}h` : '',
      badgeVariant: 'manual',
    }
  }
  if (manual) {
    return { primary: manual, badge: '手填', badgeVariant: 'manual' }
  }
  return { primary: '0.0', badge: '', badgeVariant: 'manual' }
}

/** 手填时长和番茄钟不一致时，返回要标出的小时数 */
function manualHoursText(log: StudyDailyLog): string {
  if (log.duration_auto !== false) return ''
  const manual = Number(log.duration_hours)
  if (!Number.isFinite(manual)) return ''
  const pomoHours = (log.pomodoro_minutes ?? 0) / 60
  if (Math.abs(manual - pomoHours) < 0.05) return ''
  return manual.toFixed(1)
}

function contentOf(log: StudyDailyLog): string {
  // 接口里的 content 已经是有效正文；空字符串表示用户清空了随笔，不能再退回旧字段
  if (log.content != null) return log.content
  return log.completed_tasks || log.summary_notes || ''
}

function markCommitted(date: string, content: string) {
  committed.set(date, content)
  commitTick.value += 1
}

function baselineOf(date: string): string | undefined {
  commitTick.value
  if (committed.has(date)) return committed.get(date)
  const known = historyLogs.value.find(item => item.date === date)
  if (known) return contentOf(known)
  return undefined
}

/** 空白新日期不建档；已有日记被清空时仍要提交 */
function needsSave(date: string, content: string): boolean {
  const baseline = baselineOf(date)
  if (baseline === undefined) return content.trim().length > 0
  return baseline !== content
}

const saveState = computed((): 'idle' | 'saving' | 'saved' | 'error' => {
  if (inFlightDate.value === form.date) return 'saving'
  if (errorDate.value === form.date && errorContent.value === form.content) return 'error'
  const baseline = baselineOf(form.date)
  if (baseline !== undefined && baseline === form.content && (currentLogId.value || baseline.trim())) return 'saved'
  return 'idle'
})

// 阶段累计分科色条：番茄钟分科 + 手动登记未分科部分
const stageSegments = computed(() => {
  if (!stats.value) return []
  const parts = stats.value.by_subject.map(item => ({
    key: item.key as string,
    label: item.label,
    minutes: item.minutes,
    color: resolveSubjectColorClass(item.key, item.color),
  }))
  if (stats.value.unassigned_minutes > 0) {
    parts.push({
      key: 'unassigned',
      label: '手动登记（未分科）',
      minutes: stats.value.unassigned_minutes,
      color: 'bg-apple-gray-300',
    })
  }
  const sum = parts.reduce((acc, item) => acc + item.minutes, 0)
  return parts.map(item => ({ ...item, percent: sum ? (item.minutes / sum) * 100 : 0 }))
})

async function fetchStats() {
  try {
    stats.value = await api.getStudyTimeStats()
  } catch (e) {
    console.error('Failed to load study time stats:', e)
  }
}

// 统一提取日记正文
function getLogContent(log: StudyDailyLog): string {
  return contentOf(log) || '无文字记录'
}

function withLocalContent(log: StudyDailyLog): StudyDailyLog {
  if (logsReady.value && log.date === form.date) return { ...log, content: form.content }
  if (committed.has(log.date)) return { ...log, content: committed.get(log.date) || '' }
  return log
}

function upsertHistory(log: StudyDailyLog) {
  const merged = withLocalContent(log)
  const idx = historyLogs.value.findIndex(item => item.id === merged.id || item.date === merged.date)
  if (idx >= 0) {
    historyLogs.value[idx] = merged
    return
  }
  if (filters.search.trim()) return
  historyLogs.value = [...historyLogs.value, merged].sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0))
  historyTotal.value += 1
}

// 获取历史日记。syncForm 为 false 时只刷新列表，不覆盖正在编辑的内容。
async function fetchLogs(options: { append?: boolean; syncForm?: boolean } = {}) {
  const append = options.append === true
  const syncForm = options.syncForm !== false && !append
  const page = append ? historyPage.value + 1 : 1
  const params: Record<string, any> = { page, page_size: PAGE_SIZE }
  const keyword = filters.search.trim()
  if (keyword) params.search = keyword
  const requestId = append ? listRequestId : ++listRequestId
  try {
    const res = await api.getDailyLogs(params)
    if (requestId !== listRequestId) return
    historyTotal.value = res.total ?? 0
    historyPage.value = res.page ?? page
    historyNumPages.value = res.num_pages ?? 1
    const rows = (res.results || []).map(withLocalContent)
    if (append) {
      const seen = new Set(historyLogs.value.map(item => item.id))
      historyLogs.value.push(...rows.filter(item => !seen.has(item.id)))
    } else {
      historyLogs.value = rows
    }
    if (syncForm && !keyword && !switchingDate.value && draftDate.value === form.date) {
      await loadDateIntoForm(form.date)
    }
  } catch (e) {
    console.error('Failed to load logs:', e)
  }
}

async function loadMore() {
  if (loadingMore.value || historyPage.value >= historyNumPages.value) return
  loadingMore.value = true
  try {
    await fetchLogs({ append: true, syncForm: false })
  } finally {
    loadingMore.value = false
  }
}

function applyLogToForm(log: StudyDailyLog) {
  currentLogId.value = log.id
  form.content = contentOf(log)
  dayPomodoro.value = pomodoroOf(log)
  markCommitted(log.date, form.content)
}

/** 把指定日期载入编辑框。列表里没有时按日期再取一次，避免分页外的旧日记被当成空白。 */
async function loadDateIntoForm(targetDate: string) {
  let match = historyLogs.value.find(item => item.date === targetDate)
  if (!match) {
    try {
      const res = await api.getDailyLogs({ date: targetDate, page_size: 1 })
      if (draftDate.value !== targetDate) return
      match = (res.results || []).find(item => item.date === targetDate)
    } catch (e) {
      console.error('Failed to load daily log by date:', e)
      if (draftDate.value === targetDate && form.date !== targetDate) {
        draftDate.value = form.date
        showToast('没能读取这一天的日记', 'error')
      }
      return
    }
  }
  if (draftDate.value !== targetDate) return
  form.date = targetDate
  if (match) {
    applyLogToForm(match)
    return
  }
  currentLogId.value = null
  form.content = ''
  dayPomodoro.value = { minutes: 0, rounds: 0, by_subject: [] }
  markCommitted(targetDate, '')
}

function isAbortError(error: unknown): boolean {
  const err = error as { code?: string; name?: string }
  return err?.code === 'ERR_CANCELED' || err?.name === 'CanceledError' || err?.name === 'AbortError'
}

async function writeLog(date: string, content: string) {
  if (!needsSave(date, content)) return
  saveAbort?.abort()
  const controller = new AbortController()
  saveAbort = controller
  inFlightDate.value = date
  if (errorDate.value === date) errorDate.value = null
  try {
    const res = await api.saveDailyLog({ date, content }, controller.signal)
    if (controller.signal.aborted) return
    if (res.log) {
      markCommitted(date, content)
      if (form.date === date) currentLogId.value = res.log.id
      upsertHistory(res.log)
    }
  } catch (error: unknown) {
    if (isAbortError(error) || controller.signal.aborted) return
    console.error('Save daily log failed:', error)
    errorDate.value = date
    errorContent.value = content
    if (form.date !== date) showToast(`${date} 的日记保存失败`, 'error')
  } finally {
    if (saveAbort === controller) saveAbort = null
    if (inFlightDate.value === date) inFlightDate.value = null
  }
}

function persist(date: string, content: string): Promise<void> {
  const job = saveQueue.then(() => writeLog(date, content))
  saveQueue = job.then(() => undefined, () => undefined)
  return job
}

function clearSaveTimer() {
  if (saveTimer) {
    clearTimeout(saveTimer)
    saveTimer = null
  }
}

async function flushSave() {
  clearSaveTimer()
  await persist(form.date, form.content)
}

function scheduleAutosave() {
  if (!logsReady.value || switchingDate.value) return
  clearSaveTimer()
  const date = form.date
  const content = form.content
  if (!needsSave(date, content)) return
  saveTimer = setTimeout(() => {
    saveTimer = null
    if (form.date !== date || form.content !== content || switchingDate.value) return
    void persist(date, content)
  }, AUTOSAVE_MS)
}

function onContentBlur() {
  if (!logsReady.value || switchingDate.value) return
  void flushSave()
}

/** 离开页面时把未提交正文发出去。先中止可能更旧的在途请求，避免后写的字被盖掉。 */
function keepaliveSave() {
  clearSaveTimer()
  saveAbort?.abort()
  saveAbort = null
  const date = form.date
  const content = form.content
  if (!needsSave(date, content)) return
  void fetch('/api/v1/daily-logs/save/', {
    method: 'POST',
    headers: buildAuthHeaders(),
    credentials: 'include',
    keepalive: true,
    body: JSON.stringify({ date, content }),
  })
}

// 回到页面或番茄钟完成一轮后静默刷新：只更新统计和列表，不覆盖正在编辑的正文
async function refreshQuietly() {
  await fetchStats()
  try {
    const params: Record<string, any> = { page: 1, page_size: PAGE_SIZE }
    if (filters.search.trim()) params.search = filters.search.trim()
    const res = await api.getDailyLogs(params)
    historyTotal.value = res.total ?? historyTotal.value
    historyNumPages.value = res.num_pages ?? historyNumPages.value
    const rows = (res.results || []).map(withLocalContent)
    if (historyPage.value <= 1 && historyLogs.value.length <= PAGE_SIZE) {
      historyLogs.value = rows
      historyPage.value = res.page ?? 1
    } else {
      for (const log of rows) {
        const idx = historyLogs.value.findIndex(item => item.id === log.id || item.date === log.date)
        if (idx >= 0) historyLogs.value[idx] = log
      }
    }
    const match = historyLogs.value.find(item => item.date === form.date)
    if (!match) return
    dayPomodoro.value = pomodoroOf(match)
    if (!currentLogId.value) currentLogId.value = match.id
  } catch (e) {
    console.error('Failed to refresh daily log:', e)
  }
}

function onVisibility() {
  if (document.visibilityState === 'hidden') void flushSave()
  else if (document.visibilityState === 'visible') void refreshQuietly()
}

function requestDate(next: string) {
  if (!next || next === draftDate.value) return
  clearSaveTimer()
  const prevDate = form.date
  const prevContent = form.content
  draftDate.value = next
  switchingDate.value = true
  dateJob = dateJob.then(() => settleDate(next, prevDate, prevContent), () => settleDate(next, prevDate, prevContent))
}

async function settleDate(next: string, prevDate: string, prevContent: string) {
  if (draftDate.value !== next) return
  try {
    await persist(prevDate, prevContent)
    if (draftDate.value !== next) return
    if (needsSave(prevDate, prevContent)) {
      draftDate.value = prevDate
      showToast('这篇还没保存成功', 'error')
      return
    }
    await loadDateIntoForm(next)
  } finally {
    if (draftDate.value === form.date) switchingDate.value = false
  }
}

function onDatePicked(event: Event) {
  const next = (event.target as HTMLInputElement).value
  if (next) requestDate(next)
}

function selectToday() {
  requestDate(todayStr)
}

function scrollEditorIntoView() {
  const main = document.getElementById('main-scroll-container')
  const editor = editorCardRef.value
  if (!main || !editor) return
  const top = editor.getBoundingClientRect().top - main.getBoundingClientRect().top + main.scrollTop - 12
  main.scrollTo({ top: Math.max(0, top), behavior: 'smooth' })
}

// 历史列表“编辑此篇”：先提交当前日期，再把目标篇滚进主滚动区
async function loadLogToForm(log: StudyDailyLog) {
  if (draftDate.value !== log.date) {
    requestDate(log.date)
    await dateJob
  } else {
    await flushSave()
  }
  await nextTick()
  scrollEditorIntoView()
  contentInputRef.value?.focus({ preventScroll: true })
  showToast(`已载入 ${log.date} 的日记`)
}

function scheduleSearch() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    searchTimer = null
    void fetchLogs({ syncForm: false })
  }, SEARCH_MS)
}

function clearSearch() {
  if (searchTimer) {
    clearTimeout(searchTimer)
    searchTimer = null
  }
  filters.search = ''
  void fetchLogs({ syncForm: false })
}

function handleKeydown(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && (e.key === 's' || e.key === 'S')) {
    e.preventDefault()
    void flushSave()
  }
}

watch(() => form.content, () => {
  scheduleAutosave()
})

onMounted(async () => {
  window.addEventListener('keydown', handleKeydown)
  window.addEventListener(POMODORO_RECORDED_EVENT, refreshQuietly)
  document.addEventListener('visibilitychange', onVisibility)
  window.addEventListener('pagehide', keepaliveSave)
  await Promise.all([fetchLogs(), fetchStats()])
  logsReady.value = true
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown)
  window.removeEventListener(POMODORO_RECORDED_EVENT, refreshQuietly)
  document.removeEventListener('visibilitychange', onVisibility)
  window.removeEventListener('pagehide', keepaliveSave)
  if (searchTimer) clearTimeout(searchTimer)
  if (toastTimer) clearTimeout(toastTimer)
  keepaliveSave()
})
</script>
