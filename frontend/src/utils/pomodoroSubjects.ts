export interface PomodoroSubjectOption {
  key: string
  name: string
  short_label: string
  color: string
  order: number
  linked_subject_id?: number | null
}

export const DEFAULT_POMODORO_SUBJECTS: PomodoroSubjectOption[] = [
  { key: 'english', name: '英语', short_label: '英语', color: 'purple', order: 10 },
  { key: 'politics', name: '政治', short_label: '政治', color: 'red', order: 20 },
  { key: 'major1', name: '专业课1', short_label: '专业课1', color: 'blue', order: 30 },
  { key: 'major2', name: '专业课2', short_label: '专业课2', color: 'orange', order: 40 },
]

export const POMODORO_COLOR_CLASSES: Record<string, string> = {
  blue: 'bg-apple-blue',
  orange: 'bg-apple-orange',
  purple: 'bg-apple-purple',
  red: 'bg-apple-red',
  green: 'bg-apple-green',
  teal: 'bg-apple-teal',
  indigo: 'bg-apple-indigo',
  pink: 'bg-apple-pink',
}

const LEGACY_KEY_COLORS: Record<string, string> = {
  english: 'bg-apple-purple',
  politics: 'bg-apple-red',
  major1: 'bg-apple-blue',
  major2: 'bg-apple-orange',
  math: 'bg-apple-blue',
  chem: 'bg-apple-orange',
}

const FALLBACK_PALETTE = [
  'bg-apple-blue',
  'bg-apple-orange',
  'bg-apple-purple',
  'bg-apple-red',
  'bg-apple-green',
  'bg-apple-teal',
  'bg-apple-indigo',
  'bg-apple-pink',
]

export function resolveSubjectColorClass(key: string, color?: string): string {
  if (color && POMODORO_COLOR_CLASSES[color]) {
    return POMODORO_COLOR_CLASSES[color]
  }
  const normalizedKey = (key || '').trim().toLowerCase()
  if (normalizedKey && LEGACY_KEY_COLORS[normalizedKey]) {
    return LEGACY_KEY_COLORS[normalizedKey]
  }
  if (!normalizedKey || color === 'gray') {
    return 'bg-apple-gray-300'
  }
  let hash = 0
  for (let i = 0; i < normalizedKey.length; i += 1) {
    hash += normalizedKey.charCodeAt(i)
  }
  return FALLBACK_PALETTE[hash % FALLBACK_PALETTE.length]
}

export function normalizePomodoroSubjects(raw: unknown): PomodoroSubjectOption[] {
  if (!Array.isArray(raw)) {
    return DEFAULT_POMODORO_SUBJECTS.map(item => ({ ...item }))
  }
  const normalized: PomodoroSubjectOption[] = []
  const seen = new Set<string>()
  for (let i = 0; i < raw.length; i += 1) {
    const entry = raw[i] as Record<string, unknown> | null
    if (!entry || typeof entry !== 'object') continue
    const key = typeof entry.key === 'string' ? entry.key.trim().toLowerCase() : ''
    const name = typeof entry.name === 'string' ? entry.name.trim() : ''
    if (!key || !name || seen.has(key)) continue
    seen.add(key)
    const rawShort = typeof entry.short_label === 'string' ? entry.short_label.trim() : ''
    const rawColor = typeof entry.color === 'string' ? entry.color.trim().toLowerCase() : 'blue'
    const order = typeof entry.order === 'number' && Number.isFinite(entry.order) ? entry.order : (i + 1) * 10
    const linked = typeof entry.linked_subject_id === 'number' ? entry.linked_subject_id : null
    normalized.push({
      key,
      name,
      short_label: rawShort || name.slice(0, 4),
      color: POMODORO_COLOR_CLASSES[rawColor] ? rawColor : 'blue',
      order,
      linked_subject_id: linked,
    })
  }
  return normalized.length ? normalized : DEFAULT_POMODORO_SUBJECTS.map(item => ({ ...item }))
}

export function pickValidSubjectKey(currentKey: unknown, list: PomodoroSubjectOption[]): string {
  const normalizedKey = typeof currentKey === 'string' ? currentKey.trim().toLowerCase() : ''
  if (normalizedKey && list.some(item => item.key === normalizedKey)) {
    return normalizedKey
  }
  return list[0]?.key || 'english'
}

export function subjectGridColsClass(count: number): string {
  if (count <= 1) return 'grid-cols-1'
  if (count === 2) return 'grid-cols-2'
  if (count === 3 || count === 5 || count === 6) return 'grid-cols-3'
  return 'grid-cols-4'
}
