import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { api } from '@/api/client'
import type { PomodoroDaySummary, PomodoroSessionPayload, PomodoroSubjectItem } from '@/types'
import {
  DEFAULT_POMODORO_SUBJECTS,
  normalizePomodoroSubjects,
  pickValidSubjectKey,
} from '@/utils/pomodoroSubjects'

const STORAGE_KEY = 'kdb_pomodoro_v1'
const PENDING_KEY = 'kdb_pomodoro_pending_v1'
const TODAY_CACHE_KEY = 'kdb_pomodoro_today_v1'
const SUBJECTS_CACHE_KEY = 'kdb_pomodoro_subjects_v2'
const RECORDED_EVENT = 'kdb:pomodoro-recorded'
const AUTH_TOKEN_KEY = 'knowledge_auth_token'
const BASE_TITLE = '轻灵题库 SpriteDeck - 智能题库与错题复盘工作台'
const RING_RADIUS = 15
const RING_LENGTH = 2 * Math.PI * RING_RADIUS

export type PomodoroPhase = 'focus' | 'short' | 'long'
export type PomodoroRunState = 'idle' | 'running' | 'paused'
type SubjectId = string

interface Snapshot {
  phase: PomodoroPhase
  runState: PomodoroRunState
  endsAt: number | null
  remainingMs: number
  focusPreset: number
  subjectId: SubjectId
  date: string
  cycleCount: number
  notifyWanted: boolean
}

function dateKeyOf(time: Date): string {
  const month = String(time.getMonth() + 1).padStart(2, '0')
  const day = String(time.getDate()).padStart(2, '0')
  return `${time.getFullYear()}-${month}-${day}`
}

function todayKey(): string {
  return dateKeyOf(new Date())
}

function isPhase(value: unknown): value is PomodoroPhase {
  return value === 'focus' || value === 'short' || value === 'long'
}

function isRunState(value: unknown): value is PomodoroRunState {
  return value === 'idle' || value === 'running' || value === 'paused'
}

function isSubject(value: unknown): value is SubjectId {
  return typeof value === 'string' && value.trim().length > 0
}

function hasAuthToken(): boolean {
  try {
    return Boolean(localStorage.getItem(AUTH_TOKEN_KEY))
  } catch {
    return false
  }
}

export const usePomodoroStore = defineStore('pomodoro', () => {
  const phaseOptions: { id: PomodoroPhase; label: string }[] = [
    { id: 'focus', label: '专注' },
    { id: 'short', label: '短休' },
    { id: 'long', label: '长休' },
  ]
  const focusPresets = [25, 45, 50]
  const BREAK_MINUTES: Record<Exclude<PomodoroPhase, 'focus'>, number> = { short: 5, long: 15 }

  function readSubjectsCache(): PomodoroSubjectItem[] {
    try {
      const raw = JSON.parse(localStorage.getItem(SUBJECTS_CACHE_KEY) || 'null')
      return normalizePomodoroSubjects(raw)
    } catch {
      return DEFAULT_POMODORO_SUBJECTS.map(item => ({ ...item }))
    }
  }

  function readPending(): PomodoroSessionPayload[] {
    try {
      const list = JSON.parse(localStorage.getItem(PENDING_KEY) || '[]')
      return Array.isArray(list) ? list : []
    } catch {
      return []
    }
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

  const subjects = ref<PomodoroSubjectItem[]>(readSubjectsCache())
  const phase = ref<PomodoroPhase>('focus')
  const runState = ref<PomodoroRunState>('idle')
  const endsAt = ref<number | null>(null)
  const remainingMs = ref(25 * 60 * 1000)
  const displayMs = ref(25 * 60 * 1000)
  const focusPreset = ref(25)
  const subjectId = ref<SubjectId>(subjects.value[0]?.key || 'english')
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
  let initialized = false

  function phaseMinutes(target: PomodoroPhase, preset = focusPreset.value): number {
    if (target === 'focus') return focusPresets.includes(preset) ? preset : 25
    return BREAK_MINUTES[target]
  }

  function durationOf(target: PomodoroPhase, preset = focusPreset.value): number {
    return phaseMinutes(target, preset) * 60 * 1000
  }

  function defaultSnapshot(): Snapshot {
    return {
      phase: 'focus',
      runState: 'idle',
      endsAt: null,
      remainingMs: 25 * 60 * 1000,
      focusPreset: 25,
      subjectId: subjects.value[0]?.key || 'english',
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
        subjectId: isSubject(data.subjectId) ? data.subjectId.trim().toLowerCase() : base.subjectId,
        date: typeof data.date === 'string' ? data.date : base.date,
        cycleCount: typeof data.cycleCount === 'number' ? data.cycleCount : 0,
        notifyWanted: Boolean(data.notifyWanted),
      }
    } catch {
      return null
    }
  }

  function currentRemaining(): number {
    if (runState.value === 'running' && endsAt.value) {
      return Math.max(0, endsAt.value - Date.now())
    }
    return Math.max(0, remainingMs.value)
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

  function writePending(list: PomodoroSessionPayload[]) {
    if (list.length) localStorage.setItem(PENDING_KEY, JSON.stringify(list))
    else localStorage.removeItem(PENDING_KEY)
    pendingItems.value = list
  }

  function setServerToday(summary: PomodoroDaySummary) {
    serverToday.value = summary
    localStorage.setItem(TODAY_CACHE_KEY, JSON.stringify(summary))
  }

  async function refreshSubjects() {
    if (!hasAuthToken()) return
    try {
      const res = await api.getPomodoroSubjects()
      const nextList = normalizePomodoroSubjects(res.results)
      subjects.value = nextList
      localStorage.setItem(SUBJECTS_CACHE_KEY, JSON.stringify(nextList))
      if (runState.value === 'idle') {
        subjectId.value = pickValidSubjectKey(subjectId.value, nextList)
      }
    } catch {
      /* 离线或旧后端无该接口时沿用缓存或默认科目 */
    }
  }

  async function refreshToday() {
    if (!hasAuthToken()) return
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
    if (syncing || !hasAuthToken()) return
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
          break
        }
      }
    } finally {
      syncing = false
    }
  }

  async function syncAndRefresh() {
    if (!hasAuthToken()) return
    await Promise.all([refreshSubjects(), syncPending()])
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
    if (typeof document === 'undefined') return
    if (runState.value === 'idle') {
      document.title = BASE_TITLE
      return
    }
    const totalSeconds = Math.ceil(displayMs.value / 1000)
    const mm = String(Math.floor(totalSeconds / 60)).padStart(2, '0')
    const ss = String(totalSeconds % 60).padStart(2, '0')
    const tag = phase.value === 'focus' ? '专注' : phase.value === 'short' ? '短休' : '长休'
    document.title = `${mm}:${ss} ${tag} · 轻灵题库 SpriteDeck`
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

  // 今日完成情况 = 服务器已记录 + 本机还没传上去的轮次
  const pendingToday = computed(() => pendingItems.value.filter(item => item.date === dateKey.value))
  const todaySummary = computed(() => (serverToday.value?.date === dateKey.value ? serverToday.value : null))
  const doneToday = computed(() => (todaySummary.value?.rounds ?? 0) + pendingToday.value.length)
  const minutesToday = computed(() =>
    (todaySummary.value?.minutes ?? 0) + pendingToday.value.reduce((sum, item) => sum + item.minutes, 0),
  )

  function subjectLabel(id = subjectId.value): string {
    const matched = subjects.value.find(item => item.key === id)
    if (matched) return matched.short_label || matched.name
    const fromToday = todaySummary.value?.by_subject.find(item => item.key === id)
    return fromToday?.label ?? (id || '考研')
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

  function notify(finished: PomodoroPhase, subject: SubjectId) {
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
    const next: PomodoroPhase = finished !== 'focus'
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

  function setPhase(next: PomodoroPhase) {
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

  function setSubject(key: string) {
    if (!isSubject(key) || key === subjectId.value) return
    subjectId.value = key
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

  function onStorage(event: StorageEvent) {
    if (event.key === PENDING_KEY) {
      pendingItems.value = readPending()
      return
    }
    if (event.key === TODAY_CACHE_KEY) {
      serverToday.value = readTodayCache()
      return
    }
    if (event.key === SUBJECTS_CACHE_KEY) {
      subjects.value = readSubjectsCache()
      if (runState.value === 'idle') {
        subjectId.value = pickValidSubjectKey(subjectId.value, subjects.value)
      }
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
    if (hasAuthToken()) {
      void syncAndRefresh()
    }
  }

  function onOnline() {
    if (hasAuthToken()) {
      void syncAndRefresh()
    }
  }

  watch(runState, (state) => {
    if (state === 'running') {
      startTicker()
      armEndTimer()
    } else {
      stopTicker()
      clearEndTimer()
    }
  })

  function init() {
    if (initialized) return
    initialized = true
    const saved = readRaw()
    if (saved) applySnapshot(saved)
    if (runState.value === 'running' && currentRemaining() <= 0) {
      finishPhase()
    } else {
      displayMs.value = currentRemaining()
    }
    if (runState.value === 'running') {
      startTicker()
      armEndTimer()
    }
    window.addEventListener('storage', onStorage)
    window.addEventListener('online', onOnline)
    document.addEventListener('visibilitychange', onVisible)
    syncTitle()
  }

  function dispose() {
    if (!initialized) return
    initialized = false
    stopTicker()
    clearEndTimer()
    window.removeEventListener('storage', onStorage)
    window.removeEventListener('online', onOnline)
    document.removeEventListener('visibilitychange', onVisible)
    if (typeof document !== 'undefined') {
      document.title = BASE_TITLE
    }
  }

  const minutesText = computed(() => String(Math.floor(displayMs.value / 60000)).padStart(2, '0'))
  const secondsText = computed(() => String(Math.floor((displayMs.value % 60000) / 1000)).padStart(2, '0'))

  const progress = computed(() => {
    const total = durationOf(phase.value)
    if (total <= 0) return 0
    const spent = 1 - displayMs.value / total
    return Math.min(100, Math.max(0, spent * 100))
  })

  const phaseColor = computed(() => {
    if (phase.value === 'short') return '#2E6B47'
    if (phase.value === 'long') return '#9A5B13'
    return '#BD5836'
  })

  const phaseButtonClass = computed(() => {
    if (phase.value === 'short') return 'bg-status-mounted-text'
    if (phase.value === 'long') return 'bg-status-draft-text'
    return 'bg-accent'
  })

  const phaseLabel = computed(() => {
    if (phase.value === 'short') return '短休'
    if (phase.value === 'long') return '长休'
    return '专注'
  })

  const currentSubjectLabel = computed(() => subjectLabel(subjectId.value))
  const roundIndex = computed(() => (cycleCount.value % 4) + 1)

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
    const action = runState.value === 'running' ? '点击暂停' : '点击开始'
    return `${phaseLabel.value} ${minutesText.value}:${secondsText.value} · ${subjectLabel()} · ${action}`
  })

  const notifyTitle = computed(() => {
    if (typeof Notification !== 'undefined' && Notification.permission === 'denied') return '浏览器已关闭通知'
    return notifyWanted.value ? '关闭完成提醒' : '到点后提醒我'
  })

  const ringLength = RING_LENGTH
  const ringOffset = computed(() => RING_LENGTH * (1 - progress.value / 100))

  // Hydrate initial state immediately so sidebar/daily-log render accurate time on first frame
  const initialSnapshot = readRaw()
  if (initialSnapshot) applySnapshot(initialSnapshot)

  return {
    subjects,
    subjectId,
    phase,
    phaseOptions,
    phaseLabel,
    runState,
    focusPreset,
    focusPresets,
    displayMs,
    minutesText,
    secondsText,
    progress,
    phaseColor,
    phaseButtonClass,
    doneToday,
    minutesToday,
    todayTitle,
    hintText,
    primaryLabel,
    compactLabel,
    collapsedTitle,
    notifyWanted,
    notifyTitle,
    currentSubjectLabel,
    ringLength,
    ringOffset,
    init,
    dispose,
    syncAndRefresh,
    toggle,
    reset,
    setPhase,
    setFocusPreset,
    setSubject,
    toggleNotify,
    subjectLabel,
  }
})
