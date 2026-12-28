<template>
  <AppModal
    :model-value="modelValue"
    :title="modalTitle"
    :subtitle="modalSubtitle"
    max-width="2xl"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="space-y-4">
      <!-- 搜索与筛选栏 -->
      <div class="flex flex-col gap-2.5">
        <div class="flex flex-wrap items-center gap-2">
          <div class="relative flex-1 min-w-[200px]">
            <Search class="w-3.5 h-3.5 text-ink-muted dark:text-dark-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" :stroke-width="1.5" />
            <input
              v-model="searchQuery"
              type="text"
              :placeholder="searchPlaceholder"
              class="apple-input w-full pl-8 text-sm h-9"
              @input="onSearchInput"
            />
          </div>

          <button
            v-if="subjectId"
            type="button"
            class="h-9 px-3 rounded-lg border text-xs font-medium transition-colors whitespace-nowrap"
            :class="onlyCurrentSubject
              ? 'bg-accent/10 border-accent/40 text-accent dark:bg-accent-dark/15 dark:border-accent-dark/40 dark:text-accent-dark'
              : 'bg-surface-card border-border-subtle text-ink-secondary dark:bg-dark-surface-card dark:border-dark-border-subtle dark:text-dark-ink-secondary'"
            @click="toggleSubjectScope"
          >
            {{ onlyCurrentSubject ? `仅看 ${stripLeadingEmoji(subjectName || '当前学科')}` : '全部学科' }}
          </button>
        </div>

        <!-- 题目模式专属：试卷类别与卷次级联筛选 -->
        <div v-if="mode === 'question'" class="grid grid-cols-1 sm:grid-cols-2 gap-2">
          <select v-model="selectedCategory" class="apple-select h-9 text-xs" @change="onCategoryChange">
            <option value="">全部试卷类别</option>
            <option v-for="cat in categoryOptions" :key="cat" :value="cat">
              {{ stripLeadingEmoji(cat) }}
            </option>
          </select>

          <select
            v-model="selectedSequence"
            class="apple-select h-9 text-xs"
            :disabled="!selectedCategory"
            @change="loadItems"
          >
            <option value="">{{ selectedCategory ? '全部卷次' : '请先选择试卷类别' }}</option>
            <option v-for="seq in sequenceOptions" :key="seq" :value="seq">
              {{ seq }}
            </option>
          </select>
        </div>
      </div>

      <!-- 候选列表 -->
      <div v-if="loading" class="py-12 flex flex-col items-center justify-center gap-2 text-xs text-ink-muted dark:text-dark-ink-muted">
        <div class="w-5 h-5 rounded-full border-2 border-accent dark:border-accent-dark border-t-transparent animate-spin"></div>
        <span>正在检索候选项...</span>
      </div>

      <div v-else-if="candidates.length" class="divide-y divide-border-subtle dark:divide-dark-border-subtle border border-border-subtle dark:border-dark-border-subtle rounded-lg overflow-hidden bg-surface-card dark:bg-dark-surface-card">
        <button
          v-for="item in candidates"
          :key="String(item.id)"
          type="button"
          class="w-full text-left px-3.5 py-3 flex items-start gap-3 transition-colors"
          :class="isSelected(item.id)
            ? 'bg-accent/8 dark:bg-accent-dark/15'
            : 'hover:bg-surface-canvas dark:hover:bg-dark-surface-inset/70'"
          @click="toggleItem(item)"
        >
          <span
            class="mt-0.5 w-4 h-4 rounded border flex items-center justify-center shrink-0 transition-colors"
            :class="isSelected(item.id)
              ? 'bg-accent border-accent text-white dark:bg-accent-dark dark:border-accent-dark'
              : 'border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card'"
          >
            <Check v-if="isSelected(item.id)" class="w-3 h-3" :stroke-width="2.5" />
          </span>

          <!-- 考点 -->
          <div v-if="mode === 'kp'" class="min-w-0 flex-1 space-y-0.5">
            <div class="flex items-center justify-between gap-2">
              <span class="text-sm font-medium text-ink-primary dark:text-dark-ink-primary truncate">
                {{ stripLeadingEmoji(item.name) }}
              </span>
              <span class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted shrink-0">
                考频 {{ item.frequency ?? 0 }}
              </span>
            </div>
            <div class="text-xs text-ink-secondary dark:text-dark-ink-secondary truncate">
              {{ stripLeadingEmoji(item.subject_name || '') }}
              <span v-if="item.chapter_name"> / {{ stripLeadingEmoji(item.chapter_name) }}</span>
            </div>
          </div>

          <!-- 错题 -->
          <div v-else-if="mode === 'mistake'" class="min-w-0 flex-1 flex items-start gap-2.5">
            <div class="w-10 h-10 rounded-md bg-surface-inset dark:bg-dark-surface-inset overflow-hidden shrink-0 flex items-center justify-center">
              <img v-if="item.image" :src="item.image" class="w-full h-full object-cover" alt="错题缩略图" />
              <span v-else class="text-[11px] font-mono text-ink-muted dark:text-dark-ink-muted">#{{ item.id }}</span>
            </div>
            <div class="min-w-0 flex-1 space-y-0.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-medium font-mono text-ink-primary dark:text-dark-ink-primary">
                  错题 #{{ item.id }}
                  <span v-if="item.source_name" class="font-sans font-normal text-ink-muted dark:text-dark-ink-muted ml-1">
                    · {{ stripLeadingEmoji(item.source_name) }}
                  </span>
                </span>
                <span
                  v-if="item.error_reason_type_display"
                  class="text-[11px] px-1.5 py-0.5 rounded bg-status-draft-bg text-status-draft-text dark:bg-dark-status-draft-bg dark:text-dark-status-draft-text shrink-0"
                >
                  {{ stripLeadingEmoji(item.error_reason_type_display) }}
                </span>
              </div>
              <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary line-clamp-2">{{ item.preview }}</p>
            </div>
          </div>

          <!-- 试卷题目 -->
          <div v-else class="min-w-0 flex-1 flex items-start gap-2.5">
            <div class="w-10 h-10 rounded-md bg-surface-inset dark:bg-dark-surface-inset overflow-hidden shrink-0 flex items-center justify-center">
              <img v-if="item.image" :src="item.image" class="w-full h-full object-cover" alt="题目缩略图" />
              <span v-else class="text-[11px] font-mono text-ink-muted dark:text-dark-ink-muted">
                {{ item.question_number ? `#${item.question_number}` : '题' }}
              </span>
            </div>
            <div class="min-w-0 flex-1 space-y-0.5">
              <div class="flex items-center justify-between gap-2">
                <span class="text-xs font-medium text-ink-primary dark:text-dark-ink-primary truncate">
                  {{ formatQuestionPaperLabel(item) }}
                </span>
                <div class="flex items-center gap-1 shrink-0">
                  <span
                    v-if="item.is_readonly"
                    class="text-[10px] px-1.5 py-0.5 rounded bg-surface-inset text-ink-secondary dark:bg-dark-surface-inset dark:text-dark-ink-secondary"
                  >
                    卡带
                  </span>
                  <span
                    v-if="item.question_type_display"
                    class="text-[10px] px-1.5 py-0.5 rounded bg-surface-inset text-ink-muted dark:bg-dark-surface-inset dark:text-dark-ink-muted max-w-[96px] truncate"
                  >
                    {{ item.question_type_display }}
                  </span>
                </div>
              </div>
              <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary line-clamp-2">{{ item.preview }}</p>
            </div>
          </div>
        </button>
      </div>

      <EmptyState
        v-else
        compact
        title="未找到匹配项"
        description="可以尝试更换关键词、切换为全部学科或清空试卷筛选"
      />
    </div>

    <template #footer>
      <span class="mr-auto text-xs text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums">
        已选 {{ draftSelected.length }} 项
      </span>
      <AppButton variant="secondary" size="sm" @click="emit('update:modelValue', false)">
        取消
      </AppButton>
      <AppButton variant="primary" size="sm" @click="handleConfirm">
        确定绑定
      </AppButton>
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Check, Search } from 'lucide-vue-next'
import { api } from '@/api/client'
import type {
  NoteRelatedKnowledgePoint,
  NoteRelatedMistake,
  NoteRelatedQuestion,
} from '@/types'
import { formatQuestionPaperLabel, toggleBindingItem } from '@/utils/sparkBindings'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import AppModal from '@/components/common/AppModal.vue'
import AppButton from '@/components/common/AppButton.vue'
import EmptyState from '@/components/common/EmptyState.vue'

type PickerMode = 'kp' | 'mistake' | 'question'

interface PaperMetaLite {
  id: number | string
  subject_id: number | string
  category_name: string
  sequence: string
  question_count?: number
  is_readonly?: boolean
}

const props = defineProps<{
  modelValue: boolean
  mode: PickerMode
  subjectId?: number
  subjectName?: string
  subjects: Array<{ id: number | string; name: string; is_readonly?: boolean }>
  papers: PaperMetaLite[]
  selectedKps: NoteRelatedKnowledgePoint[]
  selectedMistakes: NoteRelatedMistake[]
  selectedQuestions: NoteRelatedQuestion[]
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'confirm', payload: { mode: PickerMode; items: any[] }): void
}>()

const loading = ref(false)
const searchQuery = ref('')
const onlyCurrentSubject = ref(true)
const selectedCategory = ref('')
const selectedSequence = ref('')
const candidates = ref<any[]>([])
const draftSelected = ref<any[]>([])
let debounceTimer: ReturnType<typeof setTimeout> | null = null

const modalTitle = computed(() => {
  if (props.mode === 'kp') return '选择关联考点'
  if (props.mode === 'mistake') return '从错题库选择'
  return '从试卷挑选题目'
})

const modalSubtitle = computed(() => {
  if (props.mode === 'kp') return '绑定后可在阅读笔记时一键跳转复习对应考点'
  if (props.mode === 'mistake') return '支持按关键词或来源检索个人错题作为实战例证'
  return '可按试卷类别与卷次筛卷勾题，也支持绑定已插卡带试卷中的只读题目'
})

const searchPlaceholder = computed(() => {
  if (props.mode === 'kp') return '搜索考点名称...'
  if (props.mode === 'mistake') return '搜索错题题干、复盘心得或知识点...'
  return '搜索题干、题号或考点关键词...'
})

const matchingCartridgeSubjectIds = computed(() => {
  const targetName = (props.subjectName || '').trim()
  if (!targetName) return new Set<string>()
  const set = new Set<string>()
  for (const s of props.subjects) {
    if (s.is_readonly && stripLeadingEmoji(s.name) === stripLeadingEmoji(targetName)) {
      set.add(String(s.id))
    }
  }
  return set
})

const scopedPapers = computed(() => {
  if (!onlyCurrentSubject.value || !props.subjectId) return props.papers
  const targetId = String(props.subjectId)
  return props.papers.filter(p =>
    String(p.subject_id) === targetId || matchingCartridgeSubjectIds.value.has(String(p.subject_id)),
  )
})

const categoryOptions = computed(() => {
  const names = new Set<string>()
  for (const p of scopedPapers.value) {
    if (p.category_name) names.add(p.category_name)
  }
  return Array.from(names)
})

const sequenceOptions = computed(() => {
  if (!selectedCategory.value) return []
  const seqs = new Set<string>()
  for (const p of scopedPapers.value) {
    if (p.category_name === selectedCategory.value && p.sequence) seqs.add(p.sequence)
  }
  return Array.from(seqs)
})

function isSelected(id: number | string): boolean {
  const key = String(id)
  return draftSelected.value.some(item => String(item.id) === key)
}

function toggleItem(item: any) {
  draftSelected.value = toggleBindingItem(draftSelected.value, item)
}

function toggleSubjectScope() {
  onlyCurrentSubject.value = !onlyCurrentSubject.value
  selectedCategory.value = ''
  selectedSequence.value = ''
  void loadItems()
}

function onCategoryChange() {
  selectedSequence.value = ''
  void loadItems()
}

function onSearchInput() {
  if (debounceTimer) clearTimeout(debounceTimer)
  debounceTimer = setTimeout(() => {
    void loadItems()
  }, 300)
}

async function loadItems() {
  loading.value = true
  try {
    const q = searchQuery.value.trim()
    const subParam = onlyCurrentSubject.value && props.subjectId ? props.subjectId : undefined

    if (props.mode === 'kp') {
      const res = await api.getKnowledgePoints({ subject: subParam, q })
      candidates.value = (res.results || []).map(kp => ({
        id: kp.id,
        name: kp.name,
        subject_name: kp.subject,
        chapter_name: kp.chapter,
        importance: kp.importance,
        frequency: kp.frequency,
      }))
    } else if (props.mode === 'mistake') {
      const res = await api.getMistakes({
        subject: subParam,
        search: q || undefined,
        page_size: 20,
      })
      candidates.value = (res.results || []).map(m => ({
        id: m.id,
        preview: (m.custom_content || m.question?.content || '').trim().slice(0, 140) || '暂无题干详情',
        image: m.custom_image || m.question?.raw_image || m.question?.image || null,
        error_reason_type: m.error_reason_type,
        error_reason_type_display: m.error_reason_type_display,
        source_name: m.source?.name || m.source_category || '错题',
        question_id: m.question?.id ?? null,
      }))
    } else {
      const res = await api.getQuestions({
        subject: subParam,
        paper_category: selectedCategory.value || undefined,
        paper_sequence: selectedSequence.value || undefined,
        search: q || undefined,
        page_size: 20,
      })
      candidates.value = (res.results || []).map(item => ({
        id: item.id,
        is_readonly: Boolean((item as any).is_readonly),
        is_installed: true,
        paper_label: item.paper
          ? `${item.paper.category_name} · ${item.paper.sequence}`
          : ((item as any).source || ''),
        question_number: item.question_number || '',
        question_type_display: item.question_type_display || item.question_type,
        preview: (item.content || '').trim().slice(0, 140) || '暂无题干详情',
        image: item.raw_image || item.image || null,
        subject_name: item.subject?.name || '',
        year: item.year ?? null,
      }))
    }
  } catch {
    candidates.value = []
  } finally {
    loading.value = false
  }
}

function handleConfirm() {
  emit('confirm', { mode: props.mode, items: [...draftSelected.value] })
  emit('update:modelValue', false)
}

watch(
  () => [props.modelValue, props.mode] as const,
  ([open]) => {
    if (!open) return
    searchQuery.value = ''
    selectedCategory.value = ''
    selectedSequence.value = ''
    onlyCurrentSubject.value = Boolean(props.subjectId)
    if (props.mode === 'kp') {
      draftSelected.value = [...props.selectedKps]
    } else if (props.mode === 'mistake') {
      draftSelected.value = [...props.selectedMistakes]
    } else {
      draftSelected.value = [...props.selectedQuestions]
    }
    void loadItems()
  },
)
</script>
