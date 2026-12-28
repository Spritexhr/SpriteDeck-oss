<template>
  <div>
    <!-- 1. 文章编辑态 -->
    <SparkArticleEditor
      v-if="isEditing"
      :form="editingForm"
      :private-subjects="privateSubjectsList"
      :mistakes="linkedMistakesPreview"
      :saving="saving"
      @cancel="cancelEdit"
      @save="saveNote"
      @update:mistake-ids-str="onMistakeIdsStrChange"
      @open-picker="openBindingPicker"
      @remove-kp="removeBoundKp"
      @remove-mistake="removeBoundMistake"
      @remove-question="removeBoundQuestion"
    />

    <!-- 2. 文章阅读态 -->
    <SparkArticleReader
      v-else-if="activeNoteId !== null && currentNote"
      :note="currentNote"
      :readonly="isNoteReadonly(currentNote)"
      :can-fork="canForkNote(currentNote)"
      :forking="forking"
      :copied="copied"
      :can-access-admin="authStore.canAccessAdmin"
      :admin-href="typeof currentNote.id === 'number' ? getAdminUrl(`/admin/sparks/subjectspark/${currentNote.id}/change/`) : '#'"
      :source-title="getSourceMeta(currentNote)?.cartridge_title"
      :source-version="getSourceMeta(currentNote)?.version"
      @back="backToList"
      @edit="startEdit(currentNote)"
      @copy="copyContent"
      @delete="confirmDelete(currentNote)"
      @fork="handleForkNote(currentNote)"
      @open-admin="handleOpenSparkAdmin"
      @preview-image="openPreviewImage"
    />

    <!-- 3. 深链笔记未找到态 -->
    <div
      v-else-if="activeNoteId !== null && !loading && !currentNote"
      class="max-w-[820px] mx-auto rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle px-6 py-16 text-center space-y-3"
    >
      <h1 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
        未找到该笔记
      </h1>
      <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary">
        该笔记可能已被删除，或对应卡带已卸载。
      </p>
      <div class="pt-2">
        <button type="button" class="apple-btn-secondary apple-btn-sm" @click="backToList">
          返回学科笔记
        </button>
      </div>
    </div>

    <!-- 4. 默认列表态 -->
    <SparkListView
      v-else
      :loading="loading"
      :total-notes="allSparks.length"
      :filtered-notes="filteredNotes"
      :filtered-notes-total="filteredNotesTotal"
      :article-count="articleCount"
      :tip-count="tipCount"
      :filter-tabs="filterTabs"
      :selected-filter-key="selectedFilterKey"
      :note-type="filters.note_type"
      :search="filters.search"
      :is-readonly="isNoteReadonly"
      :get-source-label="getNoteSourceLabel"
      @update:search="onSearchInput"
      @clear-search="clearSearch"
      @select-filter="selectFilterKey"
      @select-type="setNoteType"
      @reset-filters="resetFilters"
      @select-note="openNote"
      @edit-note="openNoteInEdit"
      @create="startCreate"
      @go-cartridges="router.push('/cartridges')"
    />

    <SparkBindingPickerModal
      v-model="pickerOpen"
      :mode="pickerMode"
      :subject-id="editingForm.subject_id"
      :subject-name="editingSubjectName"
      :subjects="subjectsList"
      :papers="papersList"
      :selected-kps="editingForm.knowledge_points"
      :selected-mistakes="linkedMistakesPreview"
      :selected-questions="editingForm.related_questions"
      @confirm="handleBindingPickerConfirm"
    />

    <ImageLightbox :lightbox="lightbox" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, getAdminUrl, openAdminPage } from '@/api/client'
import type { NoteRelatedMistake, SubjectSpark } from '@/types'
import { useAuthStore } from '@/stores/auth'
import { useSparksStore } from '@/stores/sparks'
import { useCartridgesStore } from '@/stores/cartridges'
import { normalizeBindingIdList } from '@/utils/sparkBindings'
import { useFeedback } from '@/composables/useFeedback'
import { useImageLightbox } from '@/composables/useImageLightbox'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import SparkListView, { type SparkFilterTab } from '@/components/sparks/SparkListView.vue'
import SparkArticleReader from '@/components/sparks/SparkArticleReader.vue'
import SparkArticleEditor, { type SparkEditorForm } from '@/components/sparks/SparkArticleEditor.vue'
import SparkBindingPickerModal from '@/components/sparks/SparkBindingPickerModal.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const store = useSparksStore()
const cartridgesStore = useCartridgesStore()
const { toast, confirmDialog } = useFeedback()
const lightbox = useImageLightbox()

const loading = ref(true)
const saving = ref(false)
const forking = ref(false)
const copied = ref(false)
const isEditing = ref(false)

const allSparks = ref<SubjectSpark[]>([])
const subjectsList = ref<Array<{ id: number | string; name: string; is_readonly?: boolean }>>([])
const papersList = ref<Array<any>>([])

const pickerOpen = ref(false)
const pickerMode = ref<'kp' | 'mistake' | 'question'>('kp')

const filters = store.filters
const selectedFilterKey = ref<string>('')
// 仅在 URL 携带 spark_id 或用户点击条目时进入阅读态，默认保持列表视图
const activeNoteId = ref<string | number | null>(null)
// 记录从列表页点击「编辑」触发的笔记 ID，避免路由 watcher 将编辑态重置为阅读态
const pendingEditNoteId = ref<string | null>(null)

const editingForm = ref<SparkEditorForm>({
  id: undefined,
  title: '',
  note_type: 'ARTICLE',
  subject_id: undefined,
  content: '',
  mistake_ids_str: '',
  knowledge_points: [],
  related_questions: [],
})

const linkedMistakesPreview = ref<NoteRelatedMistake[]>([])
let searchDebounceTimer: ReturnType<typeof setTimeout> | null = null

const privateSubjectsList = computed(() =>
  subjectsList.value
    .filter(s => !s.is_readonly && /^\d+$/.test(String(s.id)))
    .map(s => ({ id: Number(s.id), name: s.name })),
)

const editingSubjectName = computed(() =>
  privateSubjectsList.value.find(s => s.id === editingForm.value.subject_id)?.name || '',
)

function getSourceMeta(note: any): any {
  return note?.source_meta || null
}

function isNoteReadonly(note: any): boolean {
  return Boolean(
    note?.is_readonly ||
      note?.source_meta?.kind === 'cartridge' ||
      String(note?.id || '').startsWith('crn-'),
  )
}

function getNoteSourceLabel(note: SubjectSpark): string {
  return getSourceMeta(note)?.cartridge_title || note.subject?.name || '卡带笔记'
}

function getCartridgeNoteNumericId(note: any): number | null {
  if (typeof note?.cartridge_note_id === 'number') return note.cartridge_note_id
  const raw = String(note?.id || '')
  if (raw.startsWith('crn-') && /^\d+$/.test(raw.slice(4))) return Number(raw.slice(4))
  return null
}

function canForkNote(note: any): boolean {
  return Boolean(
    isNoteReadonly(note) &&
      getSourceMeta(note)?.allow_fork &&
      getCartridgeNoteNumericId(note) !== null,
  )
}

function getNoteFilterKey(note: any): string {
  if (isNoteReadonly(note)) {
    const cid = getSourceMeta(note)?.cartridge_id
    return cid ? `cartridge-${cid}` : 'cartridge-unknown'
  }
  return note.subject?.id != null ? `sub-${note.subject.id}` : 'sub-none'
}

const filterTabs = computed<SparkFilterTab[]>(() => {
  const map = new Map<string, SparkFilterTab>()
  for (const note of allSparks.value) {
    const key = getNoteFilterKey(note)
    const isCart = isNoteReadonly(note)
    if (!map.has(key)) {
      const name = isCart ? getNoteSourceLabel(note) : (note.subject?.name || '未分科')
      map.set(key, { key, name, count: 0, isCartridge: isCart })
    }
    map.get(key)!.count += 1
  }
  return Array.from(map.values())
})

function matchesSearchAndFilter(note: SubjectSpark): boolean {
  if (selectedFilterKey.value && getNoteFilterKey(note) !== selectedFilterKey.value) {
    return false
  }
  if (filters.search && filters.search.trim()) {
    const q = filters.search.trim().toLowerCase()
    const hitTitle = (note.title || '').toLowerCase().includes(q)
    const hitContent = (note.content || '').toLowerCase().includes(q)
    if (!hitTitle && !hitContent) return false
  }
  return true
}

const filteredNotesTotal = computed(() =>
  allSparks.value.filter(matchesSearchAndFilter).length,
)

const articleCount = computed(() =>
  allSparks.value.filter(n => matchesSearchAndFilter(n) && n.note_type === 'ARTICLE').length,
)

const tipCount = computed(() =>
  allSparks.value.filter(n => matchesSearchAndFilter(n) && n.note_type === 'TIP').length,
)

const filteredNotes = computed(() =>
  allSparks.value.filter(note => {
    if (!matchesSearchAndFilter(note)) return false
    if (filters.note_type && note.note_type !== filters.note_type) return false
    return true
  }),
)

const currentNote = computed(() => {
  if (activeNoteId.value === null || activeNoteId.value === undefined) return null
  return allSparks.value.find(n => String(n.id) === String(activeNoteId.value)) || null
})

function scrollMainToTop() {
  const el = document.getElementById('main-scroll-container') || document.querySelector('main')
  if (el) el.scrollTop = 0
}

function buildQuery(includeSparkId: string | number | null): Record<string, string> {
  const query: Record<string, string> = {}
  if (filters.subject) query.subject = filters.subject
  if (filters.note_type) query.note_type = filters.note_type
  if (filters.search) query.search = filters.search
  if (includeSparkId !== null && includeSparkId !== undefined) {
    query.spark_id = String(includeSparkId)
  }
  return query
}

function syncFilterQuery() {
  router.replace({ path: '/sparks', query: buildQuery(activeNoteId.value) }).catch(() => {})
}

function onSearchInput(value: string) {
  filters.search = value
  syncFilterQuery()
}

function clearSearch() {
  filters.search = ''
  syncFilterQuery()
}

function selectFilterKey(key: string) {
  selectedFilterKey.value = key
  filters.subject = key.startsWith('sub-') ? key.slice(4) : ''
  syncFilterQuery()
}

function setNoteType(type: string) {
  filters.note_type = type
  syncFilterQuery()
}

function resetFilters() {
  selectedFilterKey.value = ''
  filters.subject = ''
  filters.note_type = ''
  filters.search = ''
  syncFilterQuery()
}

function openNote(note: SubjectSpark) {
  activeNoteId.value = note.id
  isEditing.value = false
  pendingEditNoteId.value = null
  if (typeof note.id === 'number') store.setSelectedNoteId(note.id)
  router.push({ path: '/sparks', query: buildQuery(note.id) }).catch(() => {})
  scrollMainToTop()
}

function openNoteInEdit(note: SubjectSpark) {
  if (isNoteReadonly(note) || typeof note.id !== 'number') return
  activeNoteId.value = note.id
  pendingEditNoteId.value = String(note.id)
  store.setSelectedNoteId(note.id)
  populateEditForm(note)
  isEditing.value = true
  router.push({ path: '/sparks', query: buildQuery(note.id) }).catch(() => {})
  scrollMainToTop()
}

function backToList() {
  isEditing.value = false
  activeNoteId.value = null
  pendingEditNoteId.value = null
  router.push({ path: '/sparks', query: buildQuery(null) }).catch(() => {})
  scrollMainToTop()
}

function populateEditForm(note: SubjectSpark) {
  editingForm.value = {
    id: typeof note.id === 'number' ? note.id : undefined,
    title: note.title,
    note_type: note.note_type || 'ARTICLE',
    subject_id: note.subject?.id ?? privateSubjectsList.value[0]?.id,
    content: note.content || '',
    mistake_ids_str: Array.isArray(note.mistake_ids)
      ? note.mistake_ids.join(', ')
      : (note.mistake_ids || ''),
    knowledge_points: Array.isArray(note.knowledge_points) ? [...note.knowledge_points] : [],
    related_questions: Array.isArray(note.related_questions) ? [...note.related_questions] : [],
  }
  linkedMistakesPreview.value = (note.related_mistakes as NoteRelatedMistake[]) || []
}

function startCreate() {
  if (privateSubjectsList.value.length === 0) {
    toast.warning('暂无可写入的个人学科，请先在后台或通过 AI 助手同步学科后再记录笔记')
    return
  }
  editingForm.value = {
    id: undefined,
    title: '',
    note_type: (filters.note_type === 'TIP' ? 'TIP' : 'ARTICLE') as 'ARTICLE' | 'TIP',
    subject_id:
      filters.subject && /^\d+$/.test(filters.subject)
        ? Number(filters.subject)
        : privateSubjectsList.value[0]?.id,
    content: '',
    mistake_ids_str: '',
    knowledge_points: [],
    related_questions: [],
  }
  linkedMistakesPreview.value = []
  isEditing.value = true
  scrollMainToTop()
}

function startEdit(note: SubjectSpark) {
  if (isNoteReadonly(note) || typeof note.id !== 'number') return
  populateEditForm(note)
  isEditing.value = true
  scrollMainToTop()
}

function cancelEdit() {
  isEditing.value = false
  pendingEditNoteId.value = null
  // 若是从新建进入编辑（无 activeNoteId），取消后直接停留在列表页
  if (activeNoteId.value === null) {
    router.replace({ path: '/sparks', query: buildQuery(null) }).catch(() => {})
  }
  scrollMainToTop()
}

function openPreviewImage(url: string, title = '笔记附件预览') {
  if (url) lightbox.open(url, title)
}

function handleOpenSparkAdmin(noteId: number) {
  void openAdminPage(`/admin/sparks/subjectspark/${noteId}/change/`, msg => toast.error(msg))
}

function openBindingPicker(mode: 'kp' | 'mistake' | 'question') {
  pickerMode.value = mode
  pickerOpen.value = true
}

function handleBindingPickerConfirm(payload: { mode: 'kp' | 'mistake' | 'question'; items: any[] }) {
  if (payload.mode === 'kp') {
    editingForm.value.knowledge_points = payload.items
  } else if (payload.mode === 'mistake') {
    linkedMistakesPreview.value = payload.items
    editingForm.value.mistake_ids_str = payload.items.map((m: NoteRelatedMistake) => m.id).join(', ')
  } else {
    editingForm.value.related_questions = payload.items
  }
}

function removeBoundKp(id: number | string) {
  editingForm.value.knowledge_points = editingForm.value.knowledge_points.filter(
    k => String(k.id) !== String(id),
  )
}

function removeBoundMistake(id: number) {
  linkedMistakesPreview.value = linkedMistakesPreview.value.filter(m => m.id !== id)
  const ids = normalizeBindingIdList(editingForm.value.mistake_ids_str).filter(
    item => String(item) !== String(id),
  )
  editingForm.value.mistake_ids_str = ids.join(', ')
}

function removeBoundQuestion(id: number | string) {
  editingForm.value.related_questions = editingForm.value.related_questions.filter(
    q => String(q.id) !== String(id),
  )
}

function onMistakeIdsStrChange(value: string) {
  editingForm.value.mistake_ids_str = value
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer)
  searchDebounceTimer = setTimeout(async () => {
    const raw = editingForm.value.mistake_ids_str.trim()
    if (!raw) {
      linkedMistakesPreview.value = []
      return
    }
    try {
      const res = await api.getMistakeBrief(raw)
      linkedMistakesPreview.value = (res.results as NoteRelatedMistake[]) || []
    } catch {
      // 忽略瞬时输入查询错误
    }
  }, 400)
}

async function handleForkNote(note: SubjectSpark) {
  const numId = getCartridgeNoteNumericId(note)
  if (numId === null) return
  forking.value = true
  try {
    const res = await cartridgesStore.forkItem('note', numId)
    cartridgesStore.bumpRevision()
    toast.success('已复刻到我的个人笔记')
    await fetchMeta()
    await fetchNotes(false)
    if (res?.new_id) {
      activeNoteId.value = res.new_id
      store.setSelectedNoteId(Number(res.new_id))
      selectedFilterKey.value = ''
      router.replace({ path: '/sparks', query: buildQuery(res.new_id) }).catch(() => {})
    }
  } catch (e: any) {
    toast.error(e?.response?.data?.error || '复刻失败，请重试')
  } finally {
    forking.value = false
  }
}

async function saveNote() {
  if (!editingForm.value.title.trim()) {
    toast.warning('请输入笔记标题')
    return
  }
  if (!editingForm.value.subject_id) {
    toast.warning('请选择所属学科')
    return
  }
  if (!editingForm.value.content.trim()) {
    toast.warning('请输入笔记内容')
    return
  }

  try {
    saving.value = true
    const payload = {
      id: editingForm.value.id,
      title: editingForm.value.title.trim(),
      note_type: editingForm.value.note_type,
      subject_id: editingForm.value.subject_id,
      content: editingForm.value.content,
      mistake_ids: editingForm.value.mistake_ids_str,
      knowledge_point_ids: editingForm.value.knowledge_points.map(k => k.id),
      question_ids: editingForm.value.related_questions.map(q => q.id),
    }
    const res = await api.saveSpark(payload)
    if (res.success && res.spark) {
      await fetchNotes(false)
      activeNoteId.value = res.spark.id
      if (typeof res.spark.id === 'number') store.setSelectedNoteId(res.spark.id)
      isEditing.value = false
      pendingEditNoteId.value = null
      router.replace({ path: '/sparks', query: buildQuery(res.spark.id) }).catch(() => {})
      scrollMainToTop()
      toast.success('笔记已保存')
    }
  } catch (e: any) {
    toast.error('保存失败: ' + (e.response?.data?.error || e.message || '请重试'))
  } finally {
    saving.value = false
  }
}

async function confirmDelete(note: SubjectSpark) {
  if (isNoteReadonly(note) || typeof note.id !== 'number') return
  const confirmed = await confirmDialog({
    title: `删除笔记《${note.title}》？`,
    message: '删除后该笔记将移入回收站，请确认操作。',
    confirmText: '确认删除',
    cancelText: '取消',
    danger: true,
  })
  if (!confirmed) return
  try {
    await api.deleteSpark(note.id)
    await fetchNotes(false)
    activeNoteId.value = null
    isEditing.value = false
    store.setSelectedNoteId(null)
    router.replace({ path: '/sparks', query: buildQuery(null) }).catch(() => {})
    toast.success('已删除笔记')
  } catch {
    toast.error('删除失败，请重试')
  }
}

async function copyContent() {
  if (!currentNote.value?.content) return
  try {
    await navigator.clipboard.writeText(currentNote.value.content)
    copied.value = true
    setTimeout(() => { copied.value = false }, 2000)
  } catch {
    // 忽略剪贴板权限拒绝
  }
}

async function fetchNotes(syncFromRoute = true) {
  try {
    loading.value = true
    const params = { ...(cartridgesStore.scopeQueryParams || {}) }
    const res = await api.getSparks(params)
    allSparks.value = res.results || []

    if (syncFromRoute) {
      const targetId = route.query.spark_id ? String(route.query.spark_id) : null
      if (targetId) {
        activeNoteId.value = targetId
        const numericId = Number(targetId)
        if (Number.isInteger(numericId) && numericId > 0) store.setSelectedNoteId(numericId)
      } else {
        activeNoteId.value = null
      }
    }
  } catch (e) {
    console.error('Failed to load notes:', e)
  } finally {
    loading.value = false
  }
}

async function fetchMeta() {
  try {
    const meta = await api.getMeta(cartridgesStore.scopeQueryParams)
    subjectsList.value = meta.subjects || []
    papersList.value = (meta as any).papers || []
  } catch (e) {
    console.error('Failed to load metadata:', e)
  }
}

watch(
  () => cartridgesStore.revision,
  async () => {
    selectedFilterKey.value = ''
    await Promise.all([fetchMeta(), fetchNotes(true)])
  },
)

watch(
  () => route.query.spark_id,
  newId => {
    if (newId) {
      const idStr = String(newId)
      activeNoteId.value = idStr
      if (pendingEditNoteId.value === idStr) {
        pendingEditNoteId.value = null
      } else {
        isEditing.value = false
      }
      scrollMainToTop()
    } else {
      activeNoteId.value = null
      isEditing.value = false
      pendingEditNoteId.value = null
    }
  },
)

onMounted(async () => {
  if (route.query.subject) {
    filters.subject = String(route.query.subject)
    selectedFilterKey.value = `sub-${route.query.subject}`
  }
  if (route.query.note_type) filters.note_type = String(route.query.note_type)
  if (route.query.search) filters.search = String(route.query.search)

  await Promise.all([fetchMeta(), fetchNotes(true)])
})
</script>
