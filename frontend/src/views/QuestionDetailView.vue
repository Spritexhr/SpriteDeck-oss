<template>
  <div class="max-w-4xl mx-auto space-y-5">
    <!-- 顶部返回、来源与主操作栏 -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2 min-w-0">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
          @click="handleBack"
        >
          <ArrowLeft class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>{{ backButtonText }}</span>
        </button>

        <span
          v-if="question"
          class="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium"
          :class="
            isReadonly
              ? 'bg-status-unmounted-bg text-status-unmounted-text dark:bg-dark-status-unmounted-bg dark:text-dark-status-unmounted-text'
              : 'bg-surface-inset text-ink-secondary dark:bg-dark-surface-inset dark:text-dark-ink-secondary'
          "
        >
          <template v-if="isReadonly">
            {{ stripLeadingEmoji(sourceMeta?.cartridge_title || '卡带') }}<template v-if="sourceMeta?.version"> v{{ sourceMeta.version }}</template> · 只读
          </template>
          <template v-else>个人题库</template>
        </span>
      </div>

      <div v-if="question" class="flex flex-wrap items-center gap-2 shrink-0">
        <button
          v-if="canForkPaper"
          type="button"
          :disabled="forking"
          class="inline-flex items-center h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary disabled:opacity-60 transition-colors"
          @click="handleForkPaper"
        >
          {{ forking ? '复刻中...' : '复刻本卷' }}
        </button>

        <button
          type="button"
          class="inline-flex items-center gap-1.5 h-8 px-3.5 rounded-lg bg-ink-primary hover:bg-btn-primary-hover dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover text-surface-canvas dark:text-dark-surface-sidebar text-xs font-medium transition-colors"
          @click="openMistakeModal"
        >
          <Plus class="w-3.5 h-3.5 shrink-0" :stroke-width="1.75" aria-hidden="true" />
          <span>收入错题本</span>
        </button>
      </div>
    </header>

    <!-- 加载骨架 -->
    <div
      v-if="loading"
      class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl p-6 sm:p-8 space-y-4 animate-pulse"
    >
      <div class="h-5 w-1/3 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
      <div class="h-4 w-full rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
      <div class="h-4 w-5/6 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
      <div class="h-10 w-full rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
    </div>

    <!-- 未找到态 -->
    <div
      v-else-if="!question"
      class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl px-6 py-16 text-center"
    >
      <h1 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
        未找到该题目（或对应卡带已拔出）
      </h1>
    </div>

    <!-- 单栏居中阅读流（Claude 暖纸宽裕留白） -->
    <template v-else>
      <article class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl p-6 sm:p-8 space-y-5">
        <!-- 考情元信息紧凑条 -->
        <div class="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-border-subtle dark:border-dark-border-subtle text-xs">
          <div class="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-ink-secondary dark:text-dark-ink-secondary">
            <span class="font-mono tabular-nums text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">
              {{ question.question_number || `#${question.id}` }}
            </span>
            <span v-if="question.subject">{{ stripLeadingEmoji(question.subject.name) }}</span>
            <span v-if="paperLabel(question)" class="font-mono tabular-nums">{{ paperLabel(question) }}</span>
            <span>{{ stripLeadingEmoji(question.question_type_display) }}</span>
            <span v-if="question.score" class="font-mono tabular-nums">{{ question.score }} 分</span>
            <span v-if="question.page" class="font-mono tabular-nums">P.{{ question.page }}</span>
          </div>

          <div class="flex items-center gap-2 shrink-0">
            <DifficultyStars :value="question.difficulty" />
          </div>
        </div>

        <!-- 题干与公式 -->
        <div class="overflow-x-auto">
          <FormulaRenderer
            :content="question.content"
            class="detail-formula-content text-base text-ink-primary dark:text-dark-ink-primary leading-relaxed"
          />
        </div>

        <!-- 题干示意图（仅在有图时呈现） -->
        <button
          v-if="question.image"
          type="button"
          class="flex items-center gap-3 p-2 pr-4 rounded-lg border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong text-xs text-ink-secondary dark:text-dark-ink-secondary transition-colors cursor-zoom-in"
          @click="lightbox.open(question.image, '题干示意图 / 流程图')"
        >
          <img
            :src="question.image"
            class="max-h-28 max-w-[200px] object-contain rounded bg-surface-card dark:bg-dark-surface-card p-1"
            alt="题干示意图"
          />
          <span class="font-medium">点击放大查看示意图</span>
        </button>

        <!-- 选择题交互自测选项 -->
        <ChoiceOptionsList
          v-if="question.options && Object.keys(question.options).length > 0"
          :options="question.options"
          :question-type="question.question_type"
          :answer="question.answer"
          :answer-revealed="showAnswer"
        />

        <!-- 解答大题小问拆解 -->
        <div
          v-if="question.question_type !== 'CLOZE' && question.sub_questions && question.sub_questions.length > 0"
          class="space-y-2"
        >
          <h2 class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">小问拆解</h2>
          <div
            v-for="(sub, idx) in question.sub_questions"
            :key="idx"
            class="p-3 rounded-lg bg-surface-inset/50 dark:bg-dark-surface-inset/50 border border-border-subtle dark:border-dark-border-subtle text-sm text-ink-primary dark:text-dark-ink-primary overflow-x-auto"
          >
            <FormulaRenderer
              :content="typeof sub === 'object' && sub !== null ? `${(sub as any).num ? `${(sub as any).num} ` : `(${idx + 1}) `}${(sub as any).content || ''}` : `(${idx + 1}) ${sub}`"
              class="detail-formula-content"
            />
          </div>
        </div>

        <!-- 紧凑原卷切片对照条（仅在有原卷图时出现，无图零占位） -->
        <div
          v-if="question.raw_image"
          class="pt-4 border-t border-border-subtle dark:border-dark-border-subtle flex flex-wrap items-center justify-between gap-3"
        >
          <button
            type="button"
            class="inline-flex items-center gap-3 text-left group min-w-0"
            @click="lightbox.open(question.raw_image, '原题原卷扫描切片')"
          >
            <img
              :src="question.raw_image"
              class="h-14 w-24 object-contain rounded border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card p-1 shrink-0"
              alt="原卷扫描切片"
            />
            <span class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary group-hover:text-ink-primary dark:group-hover:text-dark-ink-primary transition-colors">
              原卷扫描切片（点击放大）
            </span>
          </button>

          <a
            :href="question.raw_image"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-1 text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors shrink-0"
          >
            <span>新窗口打开</span>
            <ExternalLink class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          </a>
        </div>

        <!-- 关联考点标签 -->
        <div
          v-if="question.knowledge_points && question.knowledge_points.length > 0"
          class="pt-4 border-t border-border-subtle dark:border-dark-border-subtle flex flex-wrap items-center gap-2 text-xs"
        >
          <span class="text-ink-muted dark:text-dark-ink-muted shrink-0">关联考点</span>
          <span
            v-for="kp in question.knowledge_points"
            :key="String(kp.id)"
            class="px-2 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary"
          >
            {{ kp.name }}
          </span>
        </div>
      </article>

      <!-- 参考答案与解析（默认折叠防剧透） -->
      <section class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl overflow-hidden">
        <div class="px-6 py-4 flex items-center justify-between gap-3 border-b border-border-subtle dark:border-dark-border-subtle">
          <div class="flex items-center gap-2.5">
            <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">参考答案与解析</h2>
            <span class="text-xs font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted">
              ID: {{ questionRefId }}
            </span>
          </div>

          <button
            v-if="hasAnswerContent"
            type="button"
            class="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
            @click="showAnswer = !showAnswer"
          >
            <EyeOff v-if="showAnswer" class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <Eye v-else class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>{{ showAnswer ? '收起答案' : '展开答案' }}</span>
          </button>
        </div>

        <div v-if="!hasAnswerContent" class="px-6 py-8 text-center space-y-1.5">
          <p class="text-sm font-medium text-ink-secondary dark:text-dark-ink-secondary">
            本题暂未录入标准参考答案与解析
          </p>
          <p v-if="!isReadonly" class="text-xs text-ink-muted dark:text-dark-ink-muted">
            {{ edition.missingAnswerPromptPrefix }}
            <code class="font-mono bg-surface-inset dark:bg-dark-surface-inset px-1.5 py-0.5 rounded text-accent dark:text-accent-dark">
              django_set_question_answer(question_id={{ question.id }}, answer='...')
            </code>
          </p>
        </div>

        <div
          v-else-if="!showAnswer"
          class="px-5 py-5 flex flex-wrap items-center justify-between gap-3 text-xs text-ink-secondary dark:text-dark-ink-secondary"
        >
          <span>答案已默认折叠，建议独立完成作答后再核对解析。</span>
          <button
            type="button"
            class="inline-flex items-center gap-1 h-8 px-3 rounded-md border border-border-subtle dark:border-dark-border-subtle hover:bg-surface-inset dark:hover:bg-dark-surface-inset font-medium text-ink-primary dark:text-dark-ink-primary transition-colors"
            @click="showAnswer = true"
          >
            <span>展开核对答案</span>
          </button>
        </div>

        <div v-else class="p-5 sm:p-6 space-y-5 text-sm">
          <div v-if="question.answer" class="space-y-1.5">
            <h3 class="text-xs font-semibold text-status-mounted-text dark:text-dark-status-mounted-text">
              标准答案
            </h3>
            <div class="p-3.5 rounded-lg bg-status-mounted-bg dark:bg-dark-status-mounted-bg border border-status-mounted-border dark:border-dark-status-mounted-border overflow-x-auto">
              <FormulaRenderer :content="question.answer" class="detail-formula-content text-ink-primary dark:text-dark-ink-primary font-medium" />
            </div>
          </div>

          <div
            v-if="question.analysis"
            class="space-y-1.5"
            :class="question.answer ? 'pt-4 border-t border-border-subtle dark:border-dark-border-subtle' : ''"
          >
            <h3 class="text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary">
              详细解析与解题突破口
            </h3>
            <div class="overflow-x-auto">
              <FormulaRenderer :content="question.analysis" class="detail-formula-content text-ink-primary dark:text-dark-ink-primary leading-relaxed" />
            </div>
          </div>

          <div
            v-if="question.answer_image"
            class="pt-4 border-t border-border-subtle dark:border-dark-border-subtle"
          >
            <button
              type="button"
              class="inline-flex items-center gap-3 p-2 pr-4 rounded-lg border border-border-subtle dark:border-dark-border-subtle bg-surface-canvas dark:bg-dark-surface-inset hover:border-border-strong dark:hover:border-dark-border-strong text-xs text-ink-secondary dark:text-dark-ink-secondary transition-colors cursor-zoom-in"
              @click="lightbox.open(question.answer_image, '参考答案与解析配图')"
            >
              <img
                :src="question.answer_image"
                class="max-h-36 object-contain rounded bg-surface-card dark:bg-dark-surface-card p-1"
                alt="参考答案配图"
              />
              <span>点击放大答案配图</span>
            </button>
          </div>

          <div
            v-if="question.trap_analysis"
            class="pt-4 border-t border-border-subtle dark:border-dark-border-subtle space-y-1.5"
          >
            <h3 class="text-xs font-semibold text-status-draft-text dark:text-dark-status-draft-text inline-flex items-center gap-1.5">
              <AlertTriangle class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
              <span>命题陷阱与避坑建议</span>
            </h3>
            <div class="p-3.5 rounded-lg bg-status-draft-bg dark:bg-dark-status-draft-bg border border-status-draft-border dark:border-dark-status-draft-border overflow-x-auto">
              <FormulaRenderer :content="question.trap_analysis" class="detail-formula-content text-ink-primary dark:text-dark-ink-primary leading-relaxed" />
            </div>
          </div>
        </div>
      </section>

      <RelatedNotesStrip :question-id="questionRefId" />
    </template>

    <!-- 收入错题本弹窗 -->
    <AppModal
      v-model="showMistakeModal"
      title="收入我的错题本"
      subtitle="记录本题错因与卡点，后续在错题本中持续追踪（卡带题将自动保存完整快照）"
      max-width="md"
    >
      <div class="space-y-3.5 text-xs sm:text-sm">
        <div>
          <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary mb-1">错因分类</label>
          <select v-model="mistakeForm.error_reason_type" class="apple-select w-full text-xs">
            <option value="CONCEPT">概念模糊</option>
            <option value="CALCULATION">计算失误</option>
            <option value="TRAP">命题陷阱</option>
            <option value="METHOD">技巧未掌握</option>
            <option value="READING">审题疏忽</option>
            <option value="TIME">时间不足</option>
            <option value="OTHER">其他原因</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary mb-1">我的错处 / 卡点（可选）</label>
          <textarea
            v-model="mistakeForm.my_mistake_detail"
            rows="2"
            placeholder="例如：忽略了积分上下限符号 / 边界条件未检验"
            class="w-full p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong text-xs text-ink-primary dark:text-dark-ink-primary focus:outline-none focus:border-accent dark:focus:border-accent-dark"
          ></textarea>
        </div>
        <div>
          <label class="block text-xs font-semibold text-ink-secondary dark:text-dark-ink-secondary mb-1">复盘要点 / 避坑总结（可选）</label>
          <textarea
            v-model="mistakeForm.takeaway_notes"
            rows="2"
            placeholder="例如：先画受力图再列方程"
            class="w-full p-2.5 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong text-xs text-ink-primary dark:text-dark-ink-primary focus:outline-none focus:border-accent dark:focus:border-accent-dark"
          ></textarea>
        </div>
      </div>

      <template #footer>
        <AppButton variant="ghost" size="sm" @click="showMistakeModal = false">取消</AppButton>
        <AppButton variant="primary" size="sm" :loading="savingMistake" @click="handleSubmitMistake">
          确认收入错题本
        </AppButton>
      </template>
    </AppModal>

    <ImageLightbox :lightbox="lightbox" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { AlertTriangle, ArrowLeft, ExternalLink, Eye, EyeOff, Plus } from 'lucide-vue-next'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { useCartridgesStore } from '@/stores/cartridges'
import { getEditionCopy } from '@/config/edition'
import type { Question } from '@/types'
import { paperLabel } from '@/utils/paper'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import { useImageLightbox } from '@/composables/useImageLightbox'
import { useFeedback } from '@/composables/useFeedback'
import DifficultyStars from '@/components/common/DifficultyStars.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import AppButton from '@/components/common/AppButton.vue'
import AppModal from '@/components/common/AppModal.vue'
import ChoiceOptionsList from '@/components/questions/ChoiceOptionsList.vue'
import RelatedNotesStrip from '@/components/sparks/RelatedNotesStrip.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const cartridgesStore = useCartridgesStore()
const edition = computed(() => getEditionCopy(authStore.isSingleUserMode))
const lightbox = useImageLightbox()
const { toast } = useFeedback()

const loading = ref(true)
const question = ref<Question | null>(null)
const showAnswer = ref(false)
const forking = ref(false)
const showMistakeModal = ref(false)
const savingMistake = ref(false)

const mistakeForm = reactive({
  error_reason_type: 'CONCEPT',
  my_mistake_detail: '',
  takeaway_notes: '',
})

const sourceMeta = computed<any>(() => (question.value as any)?.source_meta || null)
const isReadonly = computed(() => Boolean((question.value as any)?.is_readonly || sourceMeta.value?.kind === 'cartridge'))
const questionRefId = computed(() => String((question.value as any)?.ref_id || question.value?.id || route.params.id))
const canForkPaper = computed(() =>
  Boolean(isReadonly.value && sourceMeta.value?.allow_fork && question.value?.paper?.id)
)

const hasAnswerContent = computed(() =>
  Boolean(
    question.value &&
      (question.value.answer ||
        question.value.analysis ||
        question.value.trap_analysis ||
        question.value.answer_image)
  )
)

const isFromKnowledgeTree = computed(() => route.query.from === 'tree')
const backButtonText = computed(() => (isFromKnowledgeTree.value ? '返回考点目录' : '返回题库试卷'))

function handleBack() {
  if (isFromKnowledgeTree.value) {
    if (window.history.state && window.history.state.back) {
      router.back()
    } else {
      router.push({
        path: '/knowledge-tree',
        query: {
          subject: route.query.subject ? String(route.query.subject) : undefined,
          chapter: route.query.chapter ? String(route.query.chapter) : undefined,
          kp: route.query.kp ? String(route.query.kp) : undefined,
        },
      })
    }
  } else if (window.history.state && window.history.state.back) {
    router.back()
  } else {
    router.push('/questions')
  }
}

function openMistakeModal() {
  mistakeForm.error_reason_type = 'CONCEPT'
  mistakeForm.my_mistake_detail = ''
  mistakeForm.takeaway_notes = ''
  showMistakeModal.value = true
}

async function handleSubmitMistake() {
  if (!question.value) return
  savingMistake.value = true
  try {
    await api.createMistakeFromQuestion({
      ref_id: questionRefId.value,
      error_reason_type: mistakeForm.error_reason_type,
      my_mistake_detail: mistakeForm.my_mistake_detail.trim(),
      takeaway_notes: mistakeForm.takeaway_notes.trim(),
    })
    showMistakeModal.value = false
    toast.success('已收入我的错题本')
  } catch (e: any) {
    toast.error(e?.response?.data?.error || '收入错题本失败，请重试')
  } finally {
    savingMistake.value = false
  }
}

async function handleForkPaper() {
  if (!question.value?.paper?.id) return
  forking.value = true
  try {
    const res = await cartridgesStore.forkItem('paper', question.value.paper.id)
    cartridgesStore.bumpRevision()
    toast.success(`已复刻本卷至个人库${res?.question_count ? `（共 ${res.question_count} 题）` : ''}`)
  } catch (e: any) {
    toast.error(e?.response?.data?.error || '复刻失败，请重试')
  } finally {
    forking.value = false
  }
}

async function fetchDetail() {
  try {
    loading.value = true
    showAnswer.value = false
    const rawId = String(route.params.id || '').trim()
    if (!rawId) return
    question.value = await api.getQuestionDetail(rawId)
  } catch (e) {
    console.error('Failed to fetch question detail:', e)
    question.value = null
  } finally {
    loading.value = false
  }
}

watch(
  () => route.params.id,
  newId => {
    if (newId) {
      const mainEl = document.getElementById('main-scroll-container') || document.querySelector('main')
      if (mainEl) mainEl.scrollTop = 0
      fetchDetail()
    }
  }
)

onMounted(() => {
  const mainEl = document.getElementById('main-scroll-container') || document.querySelector('main')
  if (mainEl) mainEl.scrollTop = 0
  fetchDetail()
})
</script>

<style scoped>
.detail-formula-content :deep(p) {
  margin-bottom: 0.5rem;
}

.detail-formula-content :deep(p:last-child) {
  margin-bottom: 0;
}

.detail-formula-content :deep(.katex-display-wrapper) {
  overflow-x: auto;
  max-width: 100%;
}
</style>
