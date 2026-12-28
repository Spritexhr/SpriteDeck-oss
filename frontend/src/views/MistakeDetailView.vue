<template>
  <div class="max-w-4xl mx-auto space-y-5">
    <!-- 顶部返回与核心操作条 -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2 min-w-0">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 h-8 px-3 rounded-md border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
          @click="handleBack"
        >
          <ArrowLeft class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>返回错题本</span>
        </button>

        <div v-if="mistake" class="flex flex-wrap items-center gap-1.5 text-xs">
          <span
            v-if="mistake.subject || mistake.question?.subject"
            class="px-2 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary"
          >
            {{ stripLeadingEmoji(mistake.subject?.name || mistake.question?.subject?.name) }}
          </span>
          <span
            v-if="mistake.error_reason_type_display"
            class="px-2 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary"
          >
            {{ mistake.error_reason_type_display }}
          </span>
          <span
            v-if="mistake.week_label"
            class="text-ink-muted dark:text-dark-ink-muted font-mono tabular-nums"
          >
            {{ stripLeadingEmoji(mistake.week_label) }}
          </span>
        </div>
      </div>

      <div v-if="mistake" class="flex items-center gap-2 shrink-0">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 h-8 px-3 rounded-md border text-xs font-medium transition-colors"
          :class="
            mistake.is_starred
              ? 'bg-status-draft-bg dark:bg-dark-status-draft-bg border-status-draft-border dark:border-dark-status-draft-border text-status-draft-text dark:text-dark-status-draft-text'
              : 'bg-surface-card dark:bg-dark-surface-card border-border-strong dark:border-dark-border-strong text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset dark:hover:bg-dark-surface-inset hover:text-ink-primary dark:hover:text-dark-ink-primary'
          "
          @click="toggleStar"
        >
          <Star class="w-3.5 h-3.5 shrink-0" :class="mistake.is_starred ? 'fill-current' : ''" :stroke-width="1.5" aria-hidden="true" />
          <span>{{ mistake.is_starred ? '已星标' : '标为重点' }}</span>
        </button>

        <button
          type="button"
          class="inline-flex items-center gap-1.5 h-8 px-3.5 rounded-md text-xs font-medium transition-colors"
          :class="
            mistake.is_resolved
              ? 'bg-status-mounted-bg dark:bg-dark-status-mounted-bg border border-status-mounted-border dark:border-dark-status-mounted-border text-status-mounted-text dark:text-dark-status-mounted-text'
              : 'bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar'
          "
          @click="toggleResolve"
        >
          <CheckCircle2 v-if="mistake.is_resolved" class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>{{ mistake.is_resolved ? '已攻克' : '标记攻克' }}</span>
        </button>
      </div>
    </header>

    <!-- 加载骨架 -->
    <div v-if="loading" class="space-y-4">
      <div class="h-28 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle animate-pulse"></div>
      <div class="h-56 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle animate-pulse"></div>
    </div>

    <!-- 未找到记录 -->
    <div
      v-else-if="!mistake"
      class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl px-6 py-16 text-center space-y-3"
    >
      <h1 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">未找到该错题记录</h1>
      <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary">该错题可能已被删除或编号不存在。</p>
      <button
        type="button"
        class="h-8 px-3 rounded-md border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
        @click="handleBack"
      >
        返回错题本
      </button>
    </div>

    <!-- 单栏居中阅读流 -->
    <template v-else>
      <!-- 区段 1：紧凑掌握度与复盘打卡条 -->
      <MistakeReviewArchiveCard
        :mistake="mistake"
        :reviewing="reviewing"
        @update-mastery="updateMastery"
        @review="reviewMistake"
      />

      <!-- 区段 2：题干、可自测选项与紧凑原图对照 -->
      <article class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-[10px] p-5 sm:p-6 space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-border-subtle dark:border-dark-border-subtle text-xs">
          <div class="flex flex-wrap items-center gap-2 text-ink-secondary dark:text-dark-ink-secondary">
            <span class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">题目内容</span>
            <span
              v-if="mistake.question?.question_number"
              class="font-mono tabular-nums px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary"
            >
              [{{ mistake.question.question_number }}]
            </span>
            <span v-if="mistake.question?.question_type_display">
              {{ stripLeadingEmoji(mistake.question.question_type_display) }}
            </span>
            <span v-if="paperLabel(mistake.question)" class="font-mono tabular-nums">
              {{ paperLabel(mistake.question) }}
            </span>
          </div>

          <button
            type="button"
            class="inline-flex items-center gap-1 h-7 px-2 rounded-md text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
            title="复制题干 LaTeX 文本"
            @click="copyContent"
          >
            <Copy class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>{{ copied ? '已复制' : '复制' }}</span>
          </button>
        </div>

        <div class="overflow-x-auto">
          <FormulaRenderer
            :content="mistake.question ? mistake.question.content : mistake.custom_content"
            class="mistake-body-formula text-base text-ink-primary dark:text-dark-ink-primary leading-relaxed"
          />
        </div>

        <!-- 题干示意图 -->
        <button
          v-if="mistake.question?.image"
          type="button"
          class="inline-flex items-center gap-3 p-2 pr-4 rounded-lg border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong text-xs text-ink-secondary dark:text-dark-ink-secondary transition-colors cursor-zoom-in"
          @click="lightbox.open(mistake.question.image, '题干示意图')"
        >
          <img
            :src="mistake.question.image"
            class="max-h-28 max-w-[200px] object-contain rounded bg-surface-card dark:bg-dark-surface-card p-1"
            alt="题干示意图"
          />
          <span>点击放大示意图</span>
        </button>

        <!-- 选择题即时自测 -->
        <ChoiceOptionsList
          v-if="mistake.question?.options && Object.keys(mistake.question.options).length > 0"
          :options="mistake.question.options"
          :question-type="mistake.question.question_type"
          :answer="mistake.question.answer"
          :custom-answer="mistake.custom_answer"
          :answer-revealed="showAnswer"
        />

        <!-- 拍照原图 / 原卷切片（仅在有图时呈现） -->
        <MistakeImagePanel
          :custom-image="mistake.custom_image"
          :raw-image="mistake.question?.raw_image"
          :created-at="mistake.created_at"
          @open-lightbox="(url, title) => lightbox.open(url, title)"
        />
      </article>

      <!-- 区段 3：做题卡点与避坑心得（可原地编辑） -->
      <MistakeReflectionPanel
        v-model:draft-detail="editForm.my_mistake_detail"
        v-model:draft-takeaway="editForm.takeaway_notes"
        :error-reason-display="mistake.error_reason_type_display"
        :mistake-detail="mistake.my_mistake_detail"
        :takeaway-notes="mistake.takeaway_notes"
        :editing-detail="editingMistakeDetail"
        :editing-takeaway="editingTakeaway"
        :saving="saving"
        @start-edit="startEditField"
        @cancel-edit="cancelEditField"
        @save="saveDetailField"
      />

      <!-- 区段 4：默认折叠参考答案与命题陷阱 -->
      <MistakeAnswerSection
        v-model="showAnswer"
        :mistake="mistake"
        @preview-image="(url, title) => lightbox.open(url, title)"
      />

      <RelatedNotesStrip :mistake-id="mistake.id" />
    </template>

    <ImageLightbox :lightbox="lightbox" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowLeft, CheckCircle2, Copy, Star } from 'lucide-vue-next'
import { api } from '@/api/client'
import type { MistakeRecord } from '@/types'
import { paperLabel } from '@/utils/paper'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import { useMistakesStore } from '@/stores/mistakes'
import { useFeedback } from '@/composables/useFeedback'
import { useImageLightbox } from '@/composables/useImageLightbox'
import { useScrollRestore } from '@/composables/useScrollRestore'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import ChoiceOptionsList from '@/components/questions/ChoiceOptionsList.vue'
import MistakeImagePanel from '@/components/mistakes/MistakeImagePanel.vue'
import MistakeReviewArchiveCard from '@/components/mistakes/MistakeReviewArchiveCard.vue'
import MistakeReflectionPanel from '@/components/mistakes/MistakeReflectionPanel.vue'
import MistakeAnswerSection from '@/components/mistakes/MistakeAnswerSection.vue'
import RelatedNotesStrip from '@/components/sparks/RelatedNotesStrip.vue'

const route = useRoute()
const router = useRouter()
const mistakesStore = useMistakesStore()
const { toast } = useFeedback()
const lightbox = useImageLightbox()
const { scrollToTop } = useScrollRestore()

const loading = ref(true)
const mistake = ref<MistakeRecord | null>(null)
const showAnswer = ref(false)
const reviewing = ref(false)
const saving = ref(false)
const copied = ref(false)

const editingMistakeDetail = ref(false)
const editingTakeaway = ref(false)
const editForm = reactive({
  my_mistake_detail: '',
  takeaway_notes: '',
})

async function copyContent() {
  if (!mistake.value) return
  const text = mistake.value.question ? mistake.value.question.content : (mistake.value.custom_content || '')
  try {
    await navigator.clipboard.writeText(text)
    copied.value = true
    toast.success('已复制题干 LaTeX')
    setTimeout(() => {
      copied.value = false
    }, 2000)
  } catch (err) {
    console.error('Failed to copy text:', err)
    toast.error('复制失败，请手动复制')
  }
}

async function toggleStar() {
  if (!mistake.value) return
  try {
    const res = await api.toggleMistakeStar(mistake.value.id)
    mistake.value.is_starred = res.is_starred
    mistakesStore.updateMistakeItem(mistake.value.id, { is_starred: res.is_starred })
  } catch (e) {
    toast.error('操作失败，请重试')
  }
}

async function toggleResolve() {
  if (!mistake.value) return
  try {
    const res = await api.toggleMistakeResolve(mistake.value.id)
    mistake.value.is_resolved = res.is_resolved
    mistake.value.mastery_level = res.mastery_level
    const display = res.is_resolved
      ? '3星 彻底攻克'
      : res.mastery_level === 0
        ? '0星 重做'
        : `${res.mastery_level}星 掌握`
    mistake.value.mastery_level_display = display
    mistakesStore.updateMistakeItem(mistake.value.id, {
      is_resolved: res.is_resolved,
      mastery_level: res.mastery_level,
      mastery_level_display: display,
    })
  } catch (e) {
    toast.error('操作失败，请重试')
  }
}

async function updateMastery(level: number) {
  if (!mistake.value) return
  try {
    const updated = await api.updateMistakeDetail(mistake.value.id, { mastery_level: level })
    mistake.value.mastery_level = updated.mastery_level
    mistake.value.mastery_level_display = updated.mastery_level_display
    mistakesStore.updateMistakeItem(mistake.value.id, {
      mastery_level: updated.mastery_level,
      mastery_level_display: updated.mastery_level_display,
    })
  } catch (e) {
    toast.error('修改掌握度失败，请重试')
  }
}

async function reviewMistake(mastered: boolean) {
  if (!mistake.value) return
  try {
    reviewing.value = true
    const res = await api.reviewMistake(mistake.value.id, mastered)
    if (res.success && res.mistake) {
      mistake.value = res.mistake
      mistakesStore.updateMistakeItem(res.mistake.id, res.mistake)
      toast.success(mastered ? '已打卡：彻底掌握' : '已打卡：继续巩固')
    }
  } catch (e) {
    toast.error('打卡失败，请重试')
  } finally {
    reviewing.value = false
  }
}

function startEditField(field: 'my_mistake_detail' | 'takeaway_notes') {
  if (field === 'my_mistake_detail') {
    editForm.my_mistake_detail = mistake.value?.my_mistake_detail || ''
    editingMistakeDetail.value = true
  } else {
    editForm.takeaway_notes = mistake.value?.takeaway_notes || ''
    editingTakeaway.value = true
  }
}

function cancelEditField(field: 'my_mistake_detail' | 'takeaway_notes') {
  if (field === 'my_mistake_detail') editingMistakeDetail.value = false
  else editingTakeaway.value = false
}

async function saveDetailField(field: 'my_mistake_detail' | 'takeaway_notes') {
  if (!mistake.value) return
  try {
    saving.value = true
    const updated = await api.updateMistakeDetail(mistake.value.id, {
      [field]: editForm[field],
    })
    mistake.value[field] = updated[field]
    mistakesStore.updateMistakeItem(mistake.value.id, { [field]: updated[field] })
    cancelEditField(field)
    toast.success('已保存笔记')
  } catch (e) {
    toast.error('保存失败，请重试')
  } finally {
    saving.value = false
  }
}

async function fetchDetail() {
  const id = Number(route.params.id)
  if (!id) return
  try {
    loading.value = true
    showAnswer.value = false
    mistake.value = await api.getMistakeDetail(id)
  } catch (e) {
    console.error('Failed to load mistake detail:', e)
    mistake.value = null
  } finally {
    loading.value = false
  }
}

function handleBack() {
  const back = window.history.state?.back
  if (typeof back === 'string' && back.includes('/mistakes') && !back.includes('/mistakes/')) {
    router.back()
  } else if (back && !back.startsWith('/login')) {
    router.back()
  } else {
    const query: Record<string, string> = {}
    if (mistakesStore.filters.activeTab && mistakesStore.filters.activeTab !== 'week_due') {
      query.tab = mistakesStore.filters.activeTab
    }
    if (mistakesStore.filters.search?.trim()) query.search = mistakesStore.filters.search.trim()
    if (mistakesStore.filters.week !== '' && mistakesStore.filters.week !== null && mistakesStore.filters.week !== undefined) {
      query.week = String(mistakesStore.filters.week)
    }
    if (mistakesStore.filters.source_category) query.source_category = String(mistakesStore.filters.source_category)
    if (mistakesStore.filters.subject) query.subject = String(mistakesStore.filters.subject)
    if (mistakesStore.filters.reason) query.reason = String(mistakesStore.filters.reason)
    if (mistakesStore.filters.mastery !== '' && mistakesStore.filters.mastery !== null && mistakesStore.filters.mastery !== undefined) {
      query.mastery = String(mistakesStore.filters.mastery)
    }
    if (mistakesStore.currentPage > 1) query.page = String(mistakesStore.currentPage)
    router.push({ path: '/mistakes', query })
  }
}

watch(
  () => route.params.id,
  newId => {
    if (newId) {
      scrollToTop(false)
      fetchDetail()
    }
  }
)

onMounted(() => {
  scrollToTop(false)
  fetchDetail()
})
</script>

<style scoped>
.mistake-body-formula :deep(p) {
  margin-bottom: 0.5rem;
}

.mistake-body-formula :deep(p:last-child) {
  margin-bottom: 0;
}

.mistake-body-formula :deep(.katex-display-wrapper) {
  overflow-x: auto;
  max-width: 100%;
}
</style>
