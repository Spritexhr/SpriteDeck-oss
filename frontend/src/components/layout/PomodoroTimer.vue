<template>
  <!-- 收起态：只留一枚进度环，点击即开始或暂停 -->
  <button
    v-if="collapsed"
    type="button"
    class="mx-auto w-11 h-11 relative rounded-full spring-press"
    :title="collapsedTitle"
    :aria-label="collapsedTitle"
    @click="toggle"
  >
    <svg viewBox="0 0 36 36" class="w-11 h-11 -rotate-90">
      <circle cx="18" cy="18" r="15" fill="none" stroke="rgba(0,0,0,0.08)" stroke-width="2.5" />
      <circle
        cx="18"
        cy="18"
        r="15"
        fill="none"
        :stroke="phaseColor"
        stroke-width="2.5"
        stroke-linecap="round"
        :stroke-dasharray="ringLength"
        :stroke-dashoffset="ringOffset"
      />
    </svg>
    <span class="absolute inset-0 flex items-center justify-center text-[10px] font-mono font-bold text-apple-gray-800 tabular-nums">
      {{ compactLabel }}
    </span>
  </button>

  <section v-else class="rounded-2xl bg-white border border-black/[0.06] shadow-apple-sm p-2.5 space-y-2" aria-label="考研番茄钟">
    <div class="flex items-center justify-between gap-2">
      <div class="flex items-center gap-1.5 min-w-0">
        <svg viewBox="0 0 24 24" class="w-4 h-4 shrink-0" aria-hidden="true">
          <path fill="#FF3B30" d="M12 21.2c-4.3 0-7.2-2.7-7.2-6.3 0-4.2 3-7.1 7.2-7.1s7.2 2.9 7.2 7.1c0 3.6-2.9 6.3-7.2 6.3z" />
          <path fill="#34C759" d="M12.2 8.4c.4-1.7 1.5-3 3.1-3.6-.4 1.6-1.3 2.8-3.1 3.6z" />
          <path d="M11.6 8.6c-.8-2.2-.4-3.8 1-5" fill="none" stroke="#248A3D" stroke-width="1.3" stroke-linecap="round" />
        </svg>
        <span class="text-xs font-semibold text-apple-gray-900 tracking-tight">番茄钟</span>
      </div>
      <div class="flex items-center gap-1 shrink-0">
        <span class="text-[11px] font-mono text-apple-gray-500 tabular-nums" :title="todayTitle">今日 {{ doneToday }}</span>
        <button
          type="button"
          class="w-6 h-6 rounded-md flex items-center justify-center spring-press"
          :class="notifyWanted ? 'text-apple-red bg-apple-red/10' : 'text-apple-gray-400 hover:text-apple-gray-700 hover:bg-black/[0.04]'"
          :title="notifyTitle"
          :aria-pressed="notifyWanted"
          @click="toggleNotify"
        >
          <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75">
            <path stroke-linecap="round" stroke-linejoin="round" d="M15 17h5l-1.4-1.4A2 2 0 0118 14.2V11a6 6 0 10-12 0v3.2c0 .5-.2 1-.6 1.4L4 17h5m6 0a3 3 0 11-6 0" />
          </svg>
        </button>
      </div>
    </div>

    <div class="grid grid-cols-4 gap-1 p-0.5 rounded-lg bg-black/[0.04]" role="radiogroup" aria-label="专注科目">
      <button
        v-for="item in subjects"
        :key="item.id"
        type="button"
        role="radio"
        :aria-checked="subjectId === item.id"
        class="h-6 rounded-md text-[11px] font-medium spring-press"
        :class="subjectId === item.id ? 'bg-white text-apple-gray-900 shadow-apple-sm' : 'text-apple-gray-500 hover:text-apple-gray-800'"
        @click="subjectId = item.id"
      >
        {{ item.label }}
      </button>
    </div>

    <div class="text-center pt-0.5">
      <div
        class="text-[1.75rem] leading-none font-semibold font-mono tracking-tight tabular-nums"
        :style="{ color: phaseColor }"
        :aria-label="`剩余 ${minutesText} 分 ${secondsText} 秒`"
      >
        {{ minutesText }}:{{ secondsText }}
      </div>
      <p class="mt-1 text-[11px] text-apple-gray-500 truncate">
        {{ hintText }}
      </p>
    </div>

    <div class="h-1 rounded-full bg-black/[0.06] overflow-hidden" aria-hidden="true">
      <div
        class="h-full rounded-full"
        :style="{ width: `${progress}%`, background: phaseColor }"
      />
    </div>

    <div class="flex gap-1.5">
      <button
        type="button"
        class="flex-1 h-8 rounded-xl text-xs font-semibold text-white spring-press"
        :class="runState === 'running' ? 'bg-apple-gray-800' : phaseButtonClass"
        @click="toggle"
      >
        {{ primaryLabel }}
      </button>
      <button
        type="button"
        class="h-8 px-2.5 rounded-xl text-xs font-medium text-apple-gray-600 bg-black/[0.04] hover:bg-black/[0.07] spring-press"
        @click="reset"
      >
        重置
      </button>
    </div>

    <div class="grid grid-cols-3 gap-1 p-0.5 rounded-lg bg-black/[0.04]" role="radiogroup" aria-label="番茄阶段">
      <button
        v-for="item in phaseOptions"
        :key="item.id"
        type="button"
        role="radio"
        :aria-checked="phase === item.id"
        :disabled="runState === 'running'"
        class="h-7 rounded-lg text-[11px] font-medium spring-press disabled:opacity-40 disabled:pointer-events-none"
        :class="phase === item.id ? 'bg-white shadow-apple-sm text-apple-gray-900' : 'text-apple-gray-500 hover:bg-black/[0.04]'"
        @click="setPhase(item.id)"
      >
        {{ item.label }}
      </button>
    </div>

    <div v-if="phase === 'focus' && runState === 'idle'" class="flex items-center justify-between gap-1">
      <span class="text-[10px] text-apple-gray-400 shrink-0">专注时长</span>
      <div class="flex gap-1">
        <button
          v-for="mins in focusPresets"
          :key="mins"
          type="button"
          class="px-2 h-6 rounded-md text-[11px] font-mono font-semibold spring-press"
          :class="focusPreset === mins ? 'bg-apple-red/10 text-apple-red' : 'text-apple-gray-500 hover:bg-black/[0.04]'"
          @click="setFocusPreset(mins)"
        >
          {{ mins }}
        </button>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { api } from '@/api/client'
import type { PomodoroDaySummary, PomodoroSessionPayload } from '@/types'

defineProps<{
  collapsed?: boolean
}>()

const STORAGE_KEY = 'kdb_pomodoro_v1'
const PENDING_KEY = 'kdb_pomodoro_pending_v1'
const TODAY_CACHE_KEY = 'kdb_pomodoro_today_v1'
const RECORDED_EVENT = 'kdb:pomodoro-recorded'
const BASE_TITLE = 'Knowledge DB - 考研智能真题库与考点复盘系统'
const RING_RADIUS = 15
const RING_LENGTH = 2 * Math.PI * RING_RADIUS

type Phase = 'focus' | 'short' | 'long'
type RunState = 'idle' | 'running' | 'paused'
type SubjectId = 'math' | 'chem' | 'english' | 'politics'

interface Snapshot {
  phase: Phase
  runState: RunState
  endsAt: number | null
  remainingMs: number
  focusPreset: number
  subjectId: SubjectId
  date: string
  cycleCount: number
  notifyWanted: boolean
}

const subjects: { id: SubjectId; label: string }[] = [
  { id: 'math', label: '数学' },
  { id: 'chem', label: '化工' },
  { id: 'english', label: '英语' },
  { id: 'politics', label: '政治' },
]

const phaseOptions: { id: Phase; label: string }[] = [
  { id: 'focus', label: '专注' },
  { id: 'short', label: '短休' },
  { id: 'long', label: '长休' },
]

const focusPresets = [25, 45, 50]
const BREAK_MINUTES: Record<Exclude<Phase, 'focus'>, number> = { short: 5, long: 15 }

const phase = ref<Phase>('focus')
const runState = ref<RunState>('idle')
const endsAt = ref<number | null>(null)
const remainingMs = ref(25 * 60 * 1000)
const displayMs = ref(25 * 60 * 1000)
const focusPreset = ref(25)
const subjectId = ref<SubjectId>('math')
const dateKey = ref(todayKey())
const cycleCount = ref(0)
const notifyWanted = ref(false)
const note = ref('')
const serverToday = ref<PomodoroDaySummary | null>(readTodayCache())
const pendingItems = ref<PomodoroSessionPayload[]>(readPending())

let ticker: number | null = null
let endTimer: number | null = null
let finishing = false
let syncing = false
let todayVersion = 0

function dateKeyOf(time: Date): string {
  const month = String(time.getMonth() + 1).padStart(2, '0')
  const day = String(time.getDate()).padStart(2, '0')
  return `${time.getFullYear()}-${month}-${day}`
}

function todayKey(): string {
  return dateKeyOf(new Date())
}

function isPhase(value: unknown): value is Phase {
  return value === 'focus' || value === 'short' || value === 'long'
}

function isRunState(value: unknown): value is RunState {
  return value === 'idle' || value === 'running' || value === 'paused'
}

function isSubject(value: unknown): value is SubjectId {
  return value === 'math' || value === 'chem' || value === 'english' || value === 'politics'
}

function phaseMinutes(target: Phase, preset = focusPreset.value): number {
  if (target === 'focus') return focusPresets.includes(preset) ? preset : 25
  return BREAK_MINUTES[target]
}

function durationOf(target: Phase, preset = focusPreset.value): number {
  return phaseMinutes(target, preset) * 60 * 1000
}

function defaultSnapshot(): Snapshot {
  return {
    phase: 'focus',
    runState: 'idle',
    endsAt: null,
    remainingMs: 25 * 60 * 1000,
    focusPreset: 25,
    subjectId: 'math',
    date: todayKey(),
    cycleCount: 0,
    notifyWanted: false,
  }
}

function readRaw(): Snapshot | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const data = JSON.parse(raw) as Partial<Snapshot>
    const preset = focusPresets.includes(Number(data.focusPreset)) ? Number(data.focusPreset) : 25
    const nextPhase = isPhase(data.phase) ? data.phase : 'focus'
    const base = defaultSnapshot()
    return {
      phase: nextPhase,
      runState: isRunState(data.runState) ? data.runState : 'idle',
      endsAt: typeof data.endsAt === 'number' ? data.endsAt : null,
      remainingMs: typeof data.remainingMs === 'number' ? data.remainingMs : durationOf(nextPhase, preset),
      focusPreset: preset,
      subjectId: isSubject(data.subjectId) ? data.subjectId : 'math',
      date: typeof data.date === 'string' ? data.date : base.date,
      cycleCount: typeof data.cycleCount === 'number' ? data.cycleCount : 0,
      notifyWanted: Boolean(data.notifyWanted),
    }
  } catch {
    return null
  }
}

function applySnapshot(data: Snapshot, keepNote = false) {
  const rolled = data.date !== todayKey()
  phase.value = data.phase
  focusPreset.value = data.focusPreset
  subjectId.value = data.subjectId
  notifyWanted.value = data.notifyWanted
  dateKey.value = rolled ? todayKey() : data.date
  cycleCount.value = rolled ? 0 : data.cycleCount
  runState.value = data.runState
  endsAt.value = data.endsAt
  remainingMs.value = data.remainingMs
  displayMs.value = currentRemaining()
  if (!keepNote) note.value = ''
}

function currentRemaining(): number {
  if (runState.value === 'running' && endsAt.value) {
    return Math.max(0, endsAt.value - Date.now())
  }
  return Math.max(0, remainingMs.value)
}

function snapshot(): Snapshot {
  return {
    phase: phase.value,
    runState: runState.value,
    endsAt: endsAt.value,
    remainingMs: runState.value === 'running' ? currentRemaining() : remainingMs.value,
    focusPreset: focusPreset.value,
    subjectId: subjectId.value,
    date: dateKey.value,
    cycleCount: cycleCount.value,
    notifyWanted: notifyWanted.value,
  }
}

function persist() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(snapshot()))
}

function readPending(): PomodoroSessionPayload[] {
  try {
    const list = JSON.parse(localStorage.getItem(PENDING_KEY) || '[]')
    return Array.isArray(list) ? list : []
  } catch {
    return []
  }
}

function writePending(list: PomodoroSessionPayload[]) {
  if (list.length) localStorage.setItem(PENDING_KEY, JSON.stringify(list))
  else localStorage.removeItem(PENDING_KEY)
  pendingItems.value = list
}

function readTodayCache(): PomodoroDaySummary | null {
  try {
    const data = JSON.parse(localStorage.getItem(TODAY_CACHE_KEY) || 'null')
    if (!data || typeof data.date !== 'string') return null
    return {
      date: data.date,
      minutes: Number(data.minutes) || 0,
      rounds: Number(data.rounds) || 0,
      by_subject: Array.isArray(data.by_subject) ? data.by_subject : [],
    }
  } catch {
    return null
  }
}

function setServerToday(summary: PomodoroDaySummary) {
  serverToday.value = summary
  localStorage.setItem(TODAY_CACHE_KEY, JSON.stringify(summary))
}

// 当天完成情况以服务器为准，换设备、换浏览器打开都一致；离线时沿用上次读到的结果
async function refreshToday() {
  const version = todayVersion
  try {
    const summary = await api.getPomodoroDay(todayKey())
    if (version === todayVersion) setServerToday(summary)
  } catch {
    /* 离线或服务重启：保留缓存与待上传轮次 */
  }
}

function queueSession(item: PomodoroSessionPayload) {
  const list = readPending()
  if (list.some(entry => entry.client_id === item.client_id)) return
  writePending([...list, item])
}

function dropPending(clientId: string) {
  writePending(readPending().filter(entry => entry.client_id !== clientId))
}

async function syncPending() {
  if (syncing) return
  syncing = true
  try {
    for (const item of readPending()) {
      try {
        const res = await api.recordPomodoroSession(item)
        if (res.date === todayKey()) {
          todayVersion += 1
          setServerToday({
            date: res.date,
            minutes: res.day_minutes,
            rounds: res.day_rounds,
            by_subject: res.day_by_subject,
          })
        }
        dropPending(item.client_id)
        window.dispatchEvent(new CustomEvent(RECORDED_EVENT, { detail: res }))
      } catch (error) {
        const status = (error as { response?: { status?: number } }).response?.status
        if (status === 400) {
          dropPending(item.client_id)
          continue
        }
        // 断网、服务重启或登录过期：留在队列里，恢复后再补传
        break
      }
    }
  } finally {
    syncing = false
  }
}

async function syncAndRefresh() {
  await syncPending()
  await refreshToday()
}

function rollDate() {
  const key = todayKey()
  if (dateKey.value === key) return
  dateKey.value = key
  cycleCount.value = 0
  persist()
  void refreshToday()
}

function syncTitle() {
  if (runState.value === 'idle') {
    document.title = BASE_TITLE
    return
  }
  const totalSeconds = Math.ceil(displayMs.value / 1000)
  const mm = String(Math.floor(totalSeconds / 60)).padStart(2, '0')
  const ss = String(totalSeconds % 60).padStart(2, '0')
  const tag = phase.value === 'focus' ? '专注' : phase.value === 'short' ? '短休' : '长休'
  document.title = `${mm}:${ss} ${tag} · Knowledge DB`
}

function clearEndTimer() {
  if (endTimer !== null) {
    window.clearTimeout(endTimer)
    endTimer = null
  }
}

function armEndTimer() {
  clearEndTimer()
  if (runState.value !== 'running' || !endsAt.value) return
  const delay = Math.max(0, endsAt.value - Date.now())
  endTimer = window.setTimeout(() => {
    tick()
  }, delay + 40)
}

function startTicker() {
  if (ticker !== null) return
  ticker = window.setInterval(tick, 250)
}

function stopTicker() {
  if (ticker !== null) {
    window.clearInterval(ticker)
    ticker = null
  }
}

function subjectLabel(id = subjectId.value): string {
  return subjects.find(item => item.id === id)?.label ?? '考研'
}

function finishPhase() {
  if (finishing) return
  finishing = true
  const saved = readRaw()
  if (saved && saved.runState !== 'running' && saved.date === todayKey()) {
    applySnapshot(saved)
    persist()
    syncTitle()
    finishing = false
    return
  }

  const finished = phase.value
  const finishedSubject = subjectId.value
  const endTime = endsAt.value ?? Date.now()
  const endedOn = dateKeyOf(new Date(endTime))
  if (finished === 'focus') {
    queueSession({
      client_id: `${endTime}-${finishedSubject}`,
      subject: finishedSubject,
      minutes: focusPreset.value,
      ended_at: new Date(endTime).toISOString(),
      date: endedOn,
    })
  }
  if (finished === 'focus' && endedOn === todayKey()) {
    cycleCount.value += 1
  }
  const countedToday = finished === 'focus' && endedOn === todayKey()
  const next: Phase = finished !== 'focus'
    ? 'focus'
    : (countedToday && cycleCount.value % 4 === 0 ? 'long' : 'short')
  phase.value = next
  runState.value = 'idle'
  endsAt.value = null
  remainingMs.value = durationOf(next)
  displayMs.value = remainingMs.value
  note.value = finished === 'focus'
    ? (next === 'long' ? '四轮完成，起来走走' : `${subjectLabel(finishedSubject)}这一轮结束，短休一下`)
    : `休息结束，继续${subjectLabel(finishedSubject)}`
  chime()
  notify(finished, finishedSubject)
  persist()
  syncTitle()
  finishing = false
  void syncPending()
}

function tick() {
  rollDate()
  const left = currentRemaining()
  displayMs.value = left
  if (runState.value === 'running' && left <= 0) {
    finishPhase()
    return
  }
  syncTitle()
}

function toggle() {
  if (runState.value === 'running') {
    remainingMs.value = currentRemaining()
    endsAt.value = null
    runState.value = 'paused'
    displayMs.value = remainingMs.value
  } else {
    if (remainingMs.value <= 0) remainingMs.value = durationOf(phase.value)
    endsAt.value = Date.now() + remainingMs.value
    runState.value = 'running'
    note.value = ''
  }
  persist()
  syncTitle()
}

function reset() {
  runState.value = 'idle'
  endsAt.value = null
  remainingMs.value = durationOf(phase.value)
  displayMs.value = remainingMs.value
  note.value = ''
  persist()
  syncTitle()
}

function setPhase(next: Phase) {
  if (runState.value === 'running' || next === phase.value) return
  phase.value = next
  runState.value = 'idle'
  endsAt.value = null
  remainingMs.value = durationOf(next)
  displayMs.value = remainingMs.value
  note.value = ''
  persist()
  syncTitle()
}

function setFocusPreset(mins: number) {
  if (phase.value !== 'focus' || runState.value !== 'idle') return
  if (!focusPresets.includes(mins) || mins === focusPreset.value) return
  focusPreset.value = mins
  remainingMs.value = durationOf('focus', mins)
  displayMs.value = remainingMs.value
  persist()
}

async function toggleNotify() {
  if (notifyWanted.value) {
    notifyWanted.value = false
    persist()
    return
  }
  if (typeof Notification === 'undefined') return
  if (Notification.permission === 'denied') return
  if (Notification.permission === 'default') {
    const result = await Notification.requestPermission()
    if (result !== 'granted') return
  }
  notifyWanted.value = true
  persist()
}

function notify(finished: Phase, subject: SubjectId) {
  if (!notifyWanted.value || typeof Notification === 'undefined') return
  if (Notification.permission !== 'granted') return
  const label = subjectLabel(subject)
  const title = finished === 'focus' ? '专注结束' : '休息结束'
  const body = finished === 'focus'
    ? `${label}这一轮完成了。离开座位看一看远处。`
    : `休息好了，继续${label}。`
  try {
    new Notification(title, { body, silent: true })
  } catch {
    /* 无通知权限时忽略 */
  }
}

function chime() {
  const Ctx = window.AudioContext
    || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
  if (!Ctx) return
  try {
    const ctx = new Ctx()
    const now = ctx.currentTime
    ;[523.25, 659.25, 783.99].forEach((freq, index) => {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      const start = now + index * 0.12
      osc.type = 'sine'
      osc.frequency.value = freq
      gain.gain.setValueAtTime(0.0001, start)
      gain.gain.exponentialRampToValueAtTime(0.06, start + 0.02)
      gain.gain.exponentialRampToValueAtTime(0.0001, start + 0.42)
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.start(start)
      osc.stop(start + 0.46)
    })
    window.setTimeout(() => {
      ctx.close().catch(() => undefined)
    }, 1200)
  } catch {
    /* 自动播放受限时忽略提示音 */
  }
}

function onStorage(event: StorageEvent) {
  if (event.key === PENDING_KEY) {
    pendingItems.value = readPending()
    return
  }
  if (event.key === TODAY_CACHE_KEY) {
    serverToday.value = readTodayCache()
    return
  }
  if (event.key !== STORAGE_KEY || !event.newValue) return
  const saved = readRaw()
  if (!saved) return
  applySnapshot(saved, true)
  syncTitle()
}

function onVisible() {
  if (document.visibilityState !== 'visible') return
  tick()
  void syncAndRefresh()
}

function onOnline() {
  void syncAndRefresh()
}

watch(runState, (state) => {
  if (state === 'running') {
    startTicker()
    armEndTimer()
  } else {
    stopTicker()
    clearEndTimer()
  }
}, { immediate: true })

watch(subjectId, () => {
  persist()
})

const minutesText = computed(() => String(Math.floor(displayMs.value / 60000)).padStart(2, '0'))
const secondsText = computed(() => String(Math.floor((displayMs.value % 60000) / 1000)).padStart(2, '0'))

const progress = computed(() => {
  const total = durationOf(phase.value)
  if (total <= 0) return 0
  const spent = 1 - displayMs.value / total
  return Math.min(100, Math.max(0, spent * 100))
})

const phaseColor = computed(() => {
  if (phase.value === 'short') return '#34C759'
  if (phase.value === 'long') return '#0071e3'
  return '#FF3B30'
})

const phaseButtonClass = computed(() => {
  if (phase.value === 'short') return 'bg-apple-green'
  if (phase.value === 'long') return 'bg-apple-blue'
  return 'bg-apple-red'
})

const roundIndex = computed(() => (cycleCount.value % 4) + 1)

// 今日完成情况 = 服务器已记录 + 本机还没传上去的轮次
const pendingToday = computed(() => pendingItems.value.filter(item => item.date === dateKey.value))
const todaySummary = computed(() => (serverToday.value?.date === dateKey.value ? serverToday.value : null))
const doneToday = computed(() => (todaySummary.value?.rounds ?? 0) + pendingToday.value.length)
const minutesToday = computed(() =>
  (todaySummary.value?.minutes ?? 0) + pendingToday.value.reduce((sum, item) => sum + item.minutes, 0),
)

const todayTitle = computed(() => {
  const parts = (todaySummary.value?.by_subject ?? []).map(item => `${item.label} ${item.minutes} 分钟`)
  if (pendingToday.value.length) parts.push(`${pendingToday.value.length} 轮待同步`)
  if (!parts.length) return '今日还没有完成的番茄钟'
  return `今日 ${doneToday.value} 轮 · ${parts.join(' · ')}`
})

const hintText = computed(() => {
  if (note.value && runState.value === 'idle') return note.value
  if (runState.value === 'paused') return '已暂停，进度还在'
  if (phase.value === 'focus' && runState.value === 'running') return `${subjectLabel()} · 第 ${roundIndex.value}/4 轮`
  if (phase.value === 'short' && runState.value === 'running') return '离开座位，看看远处'
  if (phase.value === 'long' && runState.value === 'running') return '走一走，喝口水'
  if (minutesToday.value > 0) return `今日已专注 ${minutesToday.value} 分钟`
  return '选好科目，开始一轮'
})

const primaryLabel = computed(() => {
  if (runState.value === 'running') return '暂停'
  if (runState.value === 'paused') return '继续'
  return phase.value === 'focus' ? '开始专注' : '开始休息'
})

const compactLabel = computed(() => {
  if (displayMs.value < 60_000) return String(Math.max(0, Math.ceil(displayMs.value / 1000)))
  return String(Math.floor(displayMs.value / 60000))
})

const collapsedTitle = computed(() => {
  const tag = phase.value === 'focus' ? '专注' : phase.value === 'short' ? '短休' : '长休'
  const action = runState.value === 'running' ? '点击暂停' : '点击开始'
  return `${tag} ${minutesText.value}:${secondsText.value} · ${subjectLabel()} · ${action}`
})

const notifyTitle = computed(() => {
  if (typeof Notification !== 'undefined' && Notification.permission === 'denied') return '浏览器已关闭通知'
  return notifyWanted.value ? '关闭完成提醒' : '到点后提醒我'
})

const ringLength = RING_LENGTH
const ringOffset = computed(() => RING_LENGTH * (1 - progress.value / 100))

const saved = readRaw()
if (saved) applySnapshot(saved)

onMounted(() => {
  if (runState.value === 'running' && currentRemaining() <= 0) finishPhase()
  else displayMs.value = currentRemaining()
  window.addEventListener('storage', onStorage)
  window.addEventListener('online', onOnline)
  document.addEventListener('visibilitychange', onVisible)
  syncTitle()
  void syncAndRefresh()
})

onUnmounted(() => {
  stopTicker()
  clearEndTimer()
  window.removeEventListener('storage', onStorage)
  window.removeEventListener('online', onOnline)
  document.removeEventListener('visibilitychange', onVisible)
  document.title = BASE_TITLE
})
</script>
