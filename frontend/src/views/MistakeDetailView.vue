<template>
  <div class="max-w-7xl mx-auto space-y-6">
    <!-- 顶部导航与操作条 -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div class="flex items-center gap-3 flex-wrap">
        <button
          type="button"
          @click="handleBack"
          class="apple-btn-secondary py-1.5 px-3.5 text-xs font-semibold gap-2"
        >
          <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M10 19l-7-7m0 0l7-7m-7 7h18" />
          </svg>
          <span>返回错题复盘工坊</span>
        </button>

        <div v-if="mistake" class="flex flex-wrap items-center gap-1.5">
          <BadgeTag v-if="mistake.week_label" variant="primary">📅 {{ mistake.week_label }}</BadgeTag>
          <BadgeTag variant="concept">{{ mistake.error_reason_type_display }}</BadgeTag>
          <BadgeTag v-if="mistake.source || mistake.source_category" variant="neutral">
            {{ (mistake.source?.icon ? mistake.source.icon + ' ' : '') + (mistake.source?.name || mistake.source_category) }}
          </BadgeTag>
          <BadgeTag v-if="mistake.subject || mistake.question?.subject" variant="subject">
            {{ mistake.subject?.name || mistake.question?.subject?.name }}
          </BadgeTag>
          <BadgeTag v-if="mistake.is_this_week" variant="warning">本周新增</BadgeTag>
          <BadgeTag v-if="paperLabel(mistake.question)" variant="year">{{ paperLabel(mistake.question) }}</BadgeTag>
        </div>
      </div>

      <!-- 右侧快捷操作按钮群 -->
      <div v-if="mistake" class="flex items-center gap-2.5 shrink-0">
        <button
          type="button"
          @click="toggleStar"
          class="apple-btn-secondary apple-btn-sm text-xs font-semibold gap-1.5"
          :class="mistake.is_starred ? '!text-amber-700 !bg-amber-500/15 !border-amber-500/30 shadow-xs' : ''"
          title="重点星标关注"
        >
          <svg class="w-3.5 h-3.5" :fill="mistake.is_starred ? 'currentColor' : 'none'" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
          </svg>
          <span>{{ mistake.is_starred ? '已重点标星' : '标为重点' }}</span>
        </button>

        <button
          type="button"
          @click="toggleResolve"
          class="apple-btn-primary apple-btn-sm text-xs font-semibold gap-1.5"
          :class="mistake.is_resolved ? '!bg-emerald-500/15 !text-emerald-700 !border !border-emerald-500/30' : ''"
        >
          <svg v-if="mistake.is_resolved" class="w-3.5 h-3.5" viewBox="0 0 20 20" fill="currentColor">
            <path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd" />
          </svg>
          <span>{{ mistake.is_resolved ? '已彻底攻克 (归档)' : '标记攻克' }}</span>
        </button>
      </div>
    </div>

    <!-- 加载中骨架屏 -->
    <div v-if="loading" class="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <div class="lg:col-span-5 h-96 rounded-2xl glass-card animate-pulse"></div>
      <div class="lg:col-span-7 space-y-4">
        <div class="h-44 rounded-2xl glass-card animate-pulse"></div>
        <div class="h-44 rounded-2xl glass-card animate-pulse"></div>
      </div>
    </div>

    <!-- 未找到记录 -->
    <EmptyState
      v-else-if="!mistake"
      icon="✕"
      title="未找到该错题记录"
      description="该错题可能已被删除或 ID 编号不存在"
    >
      <template #action>
        <AppButton variant="primary" size="sm" @click="handleBack">
          返回错题列表
        </AppButton>
      </template>
    </EmptyState>

    <!-- 主体双栏沉浸复盘台 -->
    <div v-else class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      <!-- 左侧分栏：原图视窗、周度复盘档案、关联考点 -->
      <div class="lg:col-span-5 space-y-5 lg:sticky lg:top-20">
        <MistakeImagePanel
          :custom-image="mistake.custom_image"
          :raw-image="mistake.question?.raw_image"
          :created-at="mistake.created_at"
          @open-lightbox="(url, title) => lightbox.open(url, title)"
        />

        <MistakeReviewArchiveCard
          :mistake="mistake"
          :reviewing="reviewing"
          @update-mastery="updateMastery"
          @review="reviewMistake"
        />

        <GlassCard
          v-if="mistake.knowledge_points && mistake.knowledge_points.length > 0"
          padding="sm"
          class="space-y-3 text-xs sm:text-sm"
        >
          <h4 class="font-bold text-sm text-apple-gray-900 tracking-tight flex items-center gap-2 border-b border-black/[0.05] pb-2.5">
            <span class="w-2 h-2 rounded-full bg-apple-indigo"></span>
            归类核心考点
          </h4>
          <div class="flex flex-wrap gap-1.5">
            <router-link
              v-for="kp in mistake.knowledge_points"
              :key="kp.id"
              :to="`/knowledge-tree?kp=${kp.id}`"
              class="px-2.5 py-1 rounded-lg bg-indigo-500/8 text-apple-indigo text-xs font-semibold border border-indigo-500/15 hover:bg-indigo-500/15 spring-press transition-colors"
            >
              🎯 {{ kp.name }}
            </router-link>
          </div>
        </GlassCard>
      </div>

      <!-- 右侧分栏：题干、错因反思与避坑、自测答案与陷阱 -->
      <div class="lg:col-span-7 space-y-5">
        <GlassCard padding="md" class="space-y-4">
          <div class="flex items-center justify-between border-b border-black/[0.05] pb-3">
            <div class="flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-apple-blue"></span>
              <h3 class="text-sm font-bold text-apple-gray-900 tracking-tight">结构化题干</h3>
              <span v-if="mistake.question?.question_number" class="text-xs font-mono font-bold text-apple-gray-600 bg-black/[0.04] px-2 py-0.5 rounded-md">
                [{{ mistake.question.question_number }}]
              </span>
            </div>
            <div class="flex items-center gap-2">
              <BadgeTag v-if="mistake.question?.question_type_display" variant="calc">
                {{ mistake.question.question_type_display }}
              </BadgeTag>
              <button
                type="button"
                @click="copyContent"
                class="text-xs text-apple-gray-500 hover:text-apple-gray-800 transition-colors spring-press flex items-center gap-1"
                title="复制题干 LaTeX 文本"
              >
                <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
                  <path stroke-linecap="round" stroke-linejoin="round" d="M8 7v8a2 2 0 002 2h6M8 7V5a2 2 0 012-2h4.586a1 1 0 01.707.293l4.414 4.414a1 1 0 01.293.707V15a2 2 0 01-2 2h-2M8 7H6a2 2 0 00-2 2v10a2 2 0 002 2h8a2 2 0 002-2v-2" />
                </svg>
                <span>{{ copied ? '已复制' : '复制' }}</span>
              </button>
            </div>
          </div>

          <div class="text-base text-apple-gray-900 font-normal leading-relaxed overflow-x-auto">
            <FormulaRenderer
              :content="mistake.question ? mistake.question.content : mistake.custom_content"
              class="w-full"
            />
          </div>

          <ImagePreviewCard
            v-if="mistake.question?.image"
            :src="mistake.question.image"
            label="题干示意图 / 流程图"
            :caption="`#${mistake.question.id} 题干示意图`"
            variant="diagram"
            @preview="(url, title) => lightbox.open(url, title)"
          />

          <div
            v-if="mistake.question?.options && Object.keys(mistake.question.options).length > 0"
            class="space-y-2 pt-2 border-t border-black/[0.05]"
          >
            <div
              v-for="(val, key) in mistake.question.options"
              :key="key"
              class="flex items-start gap-3 p-3 rounded-xl bg-black/[0.02] border border-black/[0.05] text-sm text-apple-gray-800"
            >
              <span class="w-7 h-7 rounded-lg bg-white border border-black/[0.08] shadow-xs text-apple-gray-900 font-bold flex items-center justify-center shrink-0 text-xs font-mono">
                {{ key }}
              </span>
              <FormulaRenderer :content="val" class="flex-1 pt-0.5" />
            </div>
          </div>
        </GlassCard>

        <MistakeReflectionPanel
          :error-reason-display="mistake.error_reason_type_display"
          :mistake-detail="mistake.my_mistake_detail"
          :takeaway-notes="mistake.takeaway_notes"
          :editing-detail="editingMistakeDetail"
          :editing-takeaway="editingTakeaway"
          v-model:draft-detail="editForm.my_mistake_detail"
          v-model:draft-takeaway="editForm.takeaway_notes"
          :saving="saving"
          @start-edit="startEditField"
          @cancel-edit="cancelEditField"
          @save="saveDetailField"
        />

        <MistakeAnswerSection
          :mistake="mistake"
          @preview-image="(url, title) => lightbox.open(url, title)"
        />
      </div>
    </div>

    <!-- 全站统一大图灯箱 -->
    <ImageLightbox :lightbox="lightbox" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/client'
import type { MistakeRecord } from '@/types'
import { paperLabel } from '@/utils/paper'
import { useMistakesStore } from '@/stores/mistakes'
import { useFeedback } from '@/composables/useFeedback'
import { useImageLightbox } from '@/composables/useImageLightbox'
import { useScrollRestore } from '@/composables/useScrollRestore'
import GlassCard from '@/components/common/GlassCard.vue'
import BadgeTag from '@/components/common/BadgeTag.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import AppButton from '@/components/common/AppButton.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import ImagePreviewCard from '@/components/common/ImagePreviewCard.vue'
import MistakeImagePanel from '@/components/mistakes/MistakeImagePanel.vue'
import MistakeReviewArchiveCard from '@/components/mistakes/MistakeReviewArchiveCard.vue'
import MistakeReflectionPanel from '@/components/mistakes/MistakeReflectionPanel.vue'
import MistakeAnswerSection from '@/components/mistakes/MistakeAnswerSection.vue'

const route = useRoute()
const router = useRouter()
const mistakesStore = useMistakesStore()
const { toast } = useFeedback()
const lightbox = useImageLightbox()
const { scrollToTop } = useScrollRestore()

const loading = ref(true)
const mistake = ref<MistakeRecord | null>(null)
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
  (newId) => {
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
