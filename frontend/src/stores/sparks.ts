import { defineStore } from 'pinia'
import { ref, reactive } from 'vue'
import type { SubjectSpark } from '@/types'

export interface SparkFilters {
  search: string
  subject: string
  note_type: string // '' | 'ARTICLE' | 'TIP'
}

const STORAGE_FILTERS_KEY = 'knowledge_note_filters'
const STORAGE_LAST_ID_KEY = 'knowledge_note_selected_id'

function getInitialFilters(): SparkFilters {
  const defaultFilters: SparkFilters = {
    search: '',
    subject: '',
    note_type: '',
  }
  try {
    const saved = sessionStorage.getItem(STORAGE_FILTERS_KEY)
    if (saved) {
      const parsed = JSON.parse(saved)
      return { ...defaultFilters, ...parsed }
    }
  } catch (e) {
    // 忽略异常
  }
  return defaultFilters
}

function getInitialSelectedId(): string | number | null {
  try {
    const saved = sessionStorage.getItem(STORAGE_LAST_ID_KEY)
    if (saved) {
      if (saved.startsWith('crn-')) return saved
      const id = parseInt(saved, 10)
      if (!isNaN(id) && id > 0) return id
    }
  } catch (e) {
    // 忽略异常
  }
  return null
}

export const useSparksStore = defineStore('sparks', () => {
  const filters = reactive<SparkFilters>(getInitialFilters())
  const sparks = ref<SubjectSpark[]>([])
  const selectedNoteId = ref<string | number | null>(getInitialSelectedId())
  const isInitialized = ref<boolean>(false)

  function persistState() {
    try {
      sessionStorage.setItem(STORAGE_FILTERS_KEY, JSON.stringify(filters))
      if (selectedNoteId.value) {
        sessionStorage.setItem(STORAGE_LAST_ID_KEY, String(selectedNoteId.value))
      } else {
        sessionStorage.removeItem(STORAGE_LAST_ID_KEY)
      }
    } catch (e) {
      // 忽略
    }
  }

  function setSelectedNoteId(id: string | number | null) {
    selectedNoteId.value = id
    persistState()
  }

  function setSparksData(data: SubjectSpark[]) {
    sparks.value = data
    isInitialized.value = true
    // 如果没有选中的笔记或者当前选中的笔记不在列表中，默认选中第一项
    if (data.length > 0) {
      if (!selectedNoteId.value || !data.some(s => s.id === selectedNoteId.value)) {
        selectedNoteId.value = data[0].id
      }
    } else {
      selectedNoteId.value = null
    }
    persistState()
  }

  function updateFilters(newFilters: Partial<SparkFilters>) {
    Object.assign(filters, newFilters)
    persistState()
  }

  function resetFilters() {
    filters.search = ''
    filters.subject = ''
    filters.note_type = ''
    persistState()
  }

  return {
    filters,
    sparks,
    selectedNoteId,
    isInitialized,
    setSelectedNoteId,
    setSparksData,
    updateFilters,
    resetFilters,
  }
})
