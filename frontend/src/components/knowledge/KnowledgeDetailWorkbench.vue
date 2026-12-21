<template>
  <!-- 第 3 栏：沉浸式考点研读主看板 (右侧，弹性占据剩余所有宽度) -->
  <main
    class="flex-1 min-w-0 flex flex-col bg-[#FAFAFC] overflow-hidden relative"
    :class="visibleOnMobile ? 'flex' : 'hidden lg:flex'"
  >
    <!-- 模式 A：考点详情研读画卷 -->
    <template v-if="activeMode === 'kp' && activeKpDetail">
      <!-- 研读顶部导航工具条 (固定) -->
      <div class="h-11 px-4 sm:px-6 bg-white/80 backdrop-blur-md border-b border-black/[0.06] flex items-center justify-between gap-3 shrink-0 z-10 shadow-[0_1px_2px_rgba(0,0,0,0.01)]">
        <!-- 面包屑 -->
        <div class="flex items-center gap-1.5 text-xs text-apple-gray-500 truncate min-w-0">
          <span class="truncate">{{ activeKpDetail.subject }}</span>
          <span class="text-apple-gray-300">/</span>
          <span class="truncate">{{ activeKpDetail.chapter }}</span>
          <span class="text-apple-gray-300">/</span>
          <span class="font-bold text-apple-gray-900 truncate">{{ activeKpDetail.name }}</span>
        </div>

        <!-- 考点快速穿梭翻页控制器 (← / →) -->
        <div class="flex items-center gap-1.5 shrink-0">
          <button
            type="button"
            @click="emit('navigate-kp', -1)"
            :disabled="currentKpIndex <= 0"
            class="h-7 px-2.5 rounded-lg border text-xs font-semibold flex items-center gap-1 transition-all spring-press"
            :class="currentKpIndex > 0 ? 'bg-white hover:bg-apple-gray-50 text-apple-gray-700 border-black/[0.08] shadow-xs' : 'text-apple-gray-300 border-transparent cursor-not-allowed'"
            title="上一个考点 (快捷键: ↑ / K)"
          >
            <span>←</span>
            <span class="hidden sm:inline">上个考点</span>
          </button>

          <span class="text-xs font-mono font-semibold text-apple-gray-500 px-1">
            {{ currentKpIndex + 1 }} / {{ currentChapterKpsCount }}
          </span>

          <button
            type="button"
            @click="emit('navigate-kp', 1)"
            :disabled="currentKpIndex >= currentChapterKpsCount - 1"
            class="h-7 px-2.5 rounded-lg border text-xs font-semibold flex items-center gap-1 transition-all spring-press"
            :class="currentKpIndex < currentChapterKpsCount - 1 ? 'bg-white hover:bg-apple-gray-50 text-apple-gray-700 border-black/[0.08] shadow-xs' : 'text-apple-gray-300 border-transparent cursor-not-allowed'"
            title="下一个考点 (快捷键: ↓ / J)"
          >
            <span class="hidden sm:inline">下个考点</span>
            <span>→</span>
          </button>
        </div>
      </div>

      <!-- 研读主内容视窗 (独立平滑滚动，使用统一 GlassCard 与 L2 嵌套面板体系) -->
      <div ref="kpScrollRef" class="flex-1 min-h-0 overflow-y-auto p-4 sm:p-6 lg:p-8 space-y-5 pb-20">
        <div class="max-w-4xl mx-auto space-y-5">
          <!-- 考点标题总览头卡 -->
          <GlassCard padding="md" class="space-y-3">
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div class="space-y-1">
                <div class="flex items-center gap-2">
                  <span class="w-2.5 h-2.5 rounded-full bg-apple-blue"></span>
                  <span class="text-xs font-bold text-apple-blue tracking-wide uppercase font-mono">
                    {{ activeKpDetail.subject }} 核心考点突破
                  </span>
                </div>
                <h2 class="text-xl sm:text-2xl font-bold text-apple-gray-900 tracking-tight font-display">
                  {{ activeKpDetail.name }}
                </h2>
              </div>

              <div class="flex items-center gap-2 shrink-0 flex-wrap">
                <span class="text-xs px-3 py-1 rounded-full bg-amber-500/10 text-amber-800 font-bold border border-amber-500/20 font-mono shadow-xs">
                  ⭐ 重要度 {{ activeKpDetail.importance }}
                </span>
                <span class="text-xs px-3 py-1 rounded-full bg-blue-500/10 text-apple-blue font-bold border border-blue-500/20 font-mono shadow-xs">
                  {{ activeKpDetail.frequency }} 次真题考查
                </span>
              </div>
            </div>
          </GlassCard>

          <!-- 模块 1：核心公式推导与定理研读 -->
          <GlassCard v-if="activeKpDetail.core_formulas" padding="md" class="space-y-3 border-apple-blue/20">
            <div class="flex items-center justify-between border-b border-black/[0.05] pb-3">
              <div class="flex items-center gap-2 font-bold text-sm sm:text-base text-apple-gray-900 tracking-tight">
                <div class="w-6 h-6 rounded-lg bg-apple-blue/10 text-apple-blue flex items-center justify-center font-mono font-bold text-xs">
                  ∑
                </div>
                <span>核心公式与必背定理推导</span>
              </div>
              <button
                type="button"
                @click="copyFormulas(activeKpDetail.core_formulas)"
                class="apple-btn-secondary text-xs h-7 px-2.5 spring-press"
                title="复制公式 LaTeX 源码"
              >
                <span v-if="copiedFormula">已复制 ✓</span>
                <span v-else>复制 LaTeX</span>
              </button>
            </div>

            <div class="p-4 sm:p-5 rounded-xl bg-black/[0.025] border border-black/[0.05] text-apple-gray-900 text-sm sm:text-base leading-relaxed overflow-x-auto select-text">
              <FormulaRenderer :content="activeKpDetail.core_formulas" />
            </div>
          </GlassCard>

          <!-- 模块 2：出题人命题风格与避坑指南 -->
          <GlassCard v-if="activeKpDetail.examiner_style" padding="md" class="space-y-3 !bg-amber-500/[0.05] !border-amber-500/25">
            <div class="flex items-center gap-2 font-bold text-sm sm:text-base text-amber-950 tracking-tight border-b border-amber-500/15 pb-2.5">
              <span class="text-base">⚠️</span>
              <span>出题人命题风格与避坑要诀</span>
            </div>
            <div class="p-4 rounded-xl bg-white/80 border border-amber-500/20 text-apple-gray-800 text-sm sm:text-base leading-relaxed select-text">
              <FormulaRenderer :content="activeKpDetail.examiner_style" />
            </div>
          </GlassCard>

          <!-- 模块 3：考点深度剖析与破题通法 -->
          <GlassCard v-if="activeKpDetail.summary_notes" padding="md" class="space-y-3">
            <div class="flex items-center gap-2 font-bold text-sm sm:text-base text-apple-gray-900 tracking-tight border-b border-black/[0.05] pb-2.5">
              <span class="text-base">📖</span>
              <span>考点深度剖析与通法突破</span>
            </div>
            <div class="p-4 rounded-xl bg-black/[0.025] border border-black/[0.05] text-apple-gray-800 text-sm leading-relaxed select-text">
              <FormulaRenderer :content="activeKpDetail.summary_notes" />
            </div>
          </GlassCard>

          <!-- 模块 4：历年真题演练 (支持原地展开完整答案与解析) -->
          <GlassCard padding="md" class="space-y-4">
            <div class="flex items-center justify-between border-b border-black/[0.05] pb-3 gap-2">
              <div class="flex items-center gap-2 font-bold text-sm sm:text-base text-apple-gray-900 tracking-tight">
                <div class="w-6 h-6 rounded-lg bg-indigo-500/10 text-indigo-600 flex items-center justify-center font-bold text-xs">
                  ✍️
                </div>
                <span>历年考查真题即时演练 ({{ activeKpDetail.related_questions?.length || 0 }} 题)</span>
              </div>
              <router-link
                v-if="selectedChapter"
                :to="`/questions?subject=${selectedSubjectId || ''}&chapter=${selectedChapter.id}&kp=${activeKpDetail.id}`"
                class="text-xs text-apple-blue hover:text-apple-blue-hover font-semibold transition-colors spring-press shrink-0"
              >
                在题库中专项练习 →
              </router-link>
            </div>

            <div
              v-if="!activeKpDetail.related_questions || activeKpDetail.related_questions.length === 0"
              class="p-8 text-center text-xs sm:text-sm text-apple-gray-500 space-y-2 rounded-xl bg-black/[0.025] border border-dashed border-black/[0.08]"
            >
              <p class="font-semibold text-apple-gray-800">当前考点暂无直属关联真题</p>
              <p class="text-xs text-apple-gray-400">可在中栏点击“本章节历年真题专区”查看综合真题</p>
            </div>

            <div v-else class="space-y-3">
              <div
                v-for="rq in activeKpDetail.related_questions"
                :key="rq.id"
                class="rounded-xl border transition-all overflow-hidden"
                :class="expandedQuestionIds.has(rq.id) ? 'bg-white border-apple-blue/30 shadow-apple-sm' : 'bg-black/[0.025] hover:bg-black/[0.04] border-black/[0.05]'"
              >
                <!-- 题干摘要条 -->
                <div class="p-3.5 sm:p-4 flex items-start justify-between gap-3">
                  <div class="space-y-1.5 flex-1 min-w-0">
                    <div class="flex items-center gap-2 flex-wrap">
                      <span class="px-2 py-0.5 rounded-md bg-black/[0.05] text-apple-gray-800 font-mono font-bold text-xs">
                        {{ paperLabel(rq) || '未分卷' }} #{{ rq.question_number || rq.id }}
                      </span>
                      <span v-if="rq.question_type_display" class="px-2 py-0.5 rounded-md bg-blue-500/10 text-apple-blue text-[11px] font-semibold">
                        {{ rq.question_type_display }}
                      </span>
                      <span v-if="rq.score" class="text-[11px] text-apple-gray-400 font-mono">
                        {{ rq.score }} 分
                      </span>
                    </div>
                    <div class="text-xs sm:text-sm text-apple-gray-800 leading-relaxed font-sans select-text">
                      <FormulaRenderer :content="rq.content" />
                    </div>
                    <ImagePreviewCard
                      v-if="getQuestionDiagram(rq)"
                      :src="getQuestionDiagram(rq)!"
                      label="题干示意图 / 流程图"
                      :caption="`${rq.question_number || `#${rq.id}`} 题干示意图`"
                      variant="diagram"
                      compact
                      class="pt-1.5"
                      @preview="(url, title) => lightbox.open(url, title)"
                    />
                  </div>

                  <div class="flex items-center gap-1.5 shrink-0 pt-0.5">
                    <button
                      type="button"
                      @click="emit('toggle-question-expand', rq.id)"
                      class="apple-btn-secondary text-xs h-7 px-2.5 spring-press"
                    >
                      <span>{{ expandedQuestionIds.has(rq.id) ? '收起解析 ▴' : '查看解析 ▾' }}</span>
                    </button>
                    <router-link
                      :to="getQuestionLink(rq.id)"
                      class="w-7 h-7 rounded-lg bg-black/[0.04] hover:bg-black/[0.08] text-apple-blue flex items-center justify-center transition-colors spring-press"
                      title="跳转至独立真题详情做题"
                    >
                      →
                    </router-link>
                  </div>
                </div>

                <!-- 就地内联展开：标准答案与解析 -->
                <div
                  v-if="expandedQuestionIds.has(rq.id)"
                  class="px-4 pb-4 pt-2 border-t border-black/[0.05] bg-white space-y-3 text-xs sm:text-sm select-text"
                >
                  <div v-if="loadingQuestionDetail === rq.id" class="py-4 text-center text-xs text-apple-gray-400">
                    正在加载详细推导与标准解析...
                  </div>
                  <template v-else>
                    <div v-if="getQuestionAnswer(rq)" class="p-3 rounded-xl bg-emerald-500/[0.06] border border-emerald-500/20 text-emerald-900 space-y-1">
                      <span class="font-bold block text-xs">【参考答案】</span>
                      <div class="leading-relaxed">
                        <FormulaRenderer :content="getQuestionAnswer(rq)" />
                      </div>
                    </div>

                    <div v-if="getQuestionAnalysis(rq)" class="p-3.5 rounded-xl bg-black/[0.025] border border-black/[0.05] text-apple-gray-800 space-y-1.5">
                      <span class="font-bold text-apple-gray-900 block text-xs">【解题突破与推导】</span>
                      <div class="leading-relaxed">
                        <FormulaRenderer :content="getQuestionAnalysis(rq)" />
                      </div>
                    </div>

                    <ImagePreviewCard
                      v-if="getQuestionAnswerImage(rq)"
                      :src="getQuestionAnswerImage(rq)!"
                      label="参考答案与解析配图"
                      :caption="`${rq.question_number || `#${rq.id}`} 参考答案与解析配图`"
                      variant="answer"
                      compact
                      @preview="(url, title) => lightbox.open(url, title)"
                    />

                    <div v-if="getQuestionTrap(rq)" class="p-3 rounded-xl bg-amber-500/[0.06] border border-amber-500/20 text-amber-900 space-y-1">
                      <span class="font-bold block text-xs">【命题陷阱分析】</span>
                      <div class="leading-relaxed">
                        <FormulaRenderer :content="getQuestionTrap(rq)" />
                      </div>
                    </div>

                    <p
                      v-if="!getQuestionAnswer(rq) && !getQuestionAnalysis(rq) && !getQuestionAnswerImage(rq) && !getQuestionTrap(rq)"
                      class="py-3 text-center text-xs text-apple-gray-400"
                    >
                      本题暂未录入参考答案与解析
                    </p>
                  </template>
                </div>
              </div>
            </div>
          </GlassCard>
        </div>
      </div>
    </template>

    <!-- 模式 B：本章节历年真题专区 -->
    <template v-else-if="activeMode === 'questions' && selectedChapter">
      <div class="h-11 px-4 sm:px-6 bg-white/80 backdrop-blur-md border-b border-black/[0.06] flex items-center justify-between gap-3 shrink-0 z-10 shadow-[0_1px_2px_rgba(0,0,0,0.01)]">
        <div class="flex items-center gap-2 min-w-0">
          <button
            type="button"
            @click="emit('back-to-kp')"
            class="apple-btn-secondary text-xs h-7 px-2.5 spring-press flex items-center gap-1 shrink-0"
          >
            <span>←</span>
            <span>返回考点研读</span>
          </button>
          <span class="text-xs font-bold text-apple-gray-900 truncate">
            {{ selectedChapter.name }} · 历年真题库全景
          </span>
        </div>
        <router-link
          :to="`/questions?subject=${selectedSubjectId || ''}&chapter=${selectedChapter.id}`"
          class="text-xs text-apple-blue hover:text-apple-blue-hover font-semibold spring-press shrink-0"
        >
          前往题库做题 →
        </router-link>
      </div>

      <div ref="questionsScrollRef" class="flex-1 min-h-0 overflow-y-auto p-4 sm:p-6 lg:p-8 space-y-4 pb-20">
        <div class="max-w-4xl mx-auto space-y-4">
          <GlassCard
            v-for="q in chapterQuestions"
            :key="q.id"
            padding="none"
            :class="expandedQuestionIds.has(q.id) ? '!border-apple-blue/30 shadow-apple-sm' : ''"
          >
            <div class="p-4 sm:p-5 space-y-3">
              <div class="flex items-start justify-between gap-3 border-b border-black/[0.04] pb-2.5 text-xs">
                <div class="flex items-center gap-2 flex-wrap">
                  <span class="px-2 py-0.5 rounded-md bg-black/[0.05] text-apple-gray-900 font-mono font-bold">
                    {{ paperLabel(q) || '未分卷' }} #{{ q.question_number || q.id }}
                  </span>
                  <span v-if="q.question_type_display" class="px-2 py-0.5 rounded-md bg-blue-500/10 text-apple-blue font-semibold">
                    {{ q.question_type_display }}
                  </span>
                  <span v-if="q.score" class="text-apple-gray-400 font-mono">
                    {{ q.score }}分
                  </span>
                </div>
                <div class="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    @click="emit('toggle-question-expand', q.id)"
                    class="apple-btn-secondary text-xs h-7 px-2.5 spring-press"
                  >
                    <span>{{ expandedQuestionIds.has(q.id) ? '收起解析 ▴' : '查看解析 ▾' }}</span>
                  </button>
                  <router-link
                    :to="getQuestionLink(q.id)"
                    class="w-7 h-7 rounded-lg bg-black/[0.04] hover:bg-black/[0.08] text-apple-blue flex items-center justify-center transition-colors spring-press"
                    title="跳转至独立真题详情做题"
                  >
                    →
                  </router-link>
                </div>
              </div>
              <div class="text-xs sm:text-sm text-apple-gray-800 leading-relaxed font-sans select-text">
                <FormulaRenderer :content="q.content" />
              </div>
              <ImagePreviewCard
                v-if="getQuestionDiagram(q)"
                :src="getQuestionDiagram(q)!"
                label="题干示意图 / 流程图"
                :caption="`${q.question_number || `#${q.id}`} 题干示意图`"
                variant="diagram"
                compact
                @preview="(url, title) => lightbox.open(url, title)"
              />
            </div>

            <!-- 就地内联展开：标准答案与解析 -->
            <div
              v-if="expandedQuestionIds.has(q.id)"
              class="px-5 pb-5 pt-3 border-t border-black/[0.05] bg-apple-gray-50/70 space-y-3 text-xs sm:text-sm select-text"
            >
              <div v-if="loadingQuestionDetail === q.id" class="py-4 text-center text-xs text-apple-gray-400">
                正在加载详细推导与标准解析...
              </div>
              <template v-else>
                <div v-if="getQuestionAnswer(q)" class="p-3.5 rounded-xl bg-emerald-500/[0.06] border border-emerald-500/20 text-emerald-900 space-y-1">
                  <span class="font-bold block text-xs">【参考答案】</span>
                  <div class="leading-relaxed">
                    <FormulaRenderer :content="getQuestionAnswer(q)" />
                  </div>
                </div>

                <div v-if="getQuestionAnalysis(q)" class="p-3.5 rounded-xl bg-white border border-black/[0.05] text-apple-gray-800 space-y-1.5 shadow-xs">
                  <span class="font-bold text-apple-gray-900 block text-xs">【解题突破与推导】</span>
                  <div class="leading-relaxed">
                    <FormulaRenderer :content="getQuestionAnalysis(q)" />
                  </div>
                </div>

                <ImagePreviewCard
                  v-if="getQuestionAnswerImage(q)"
                  :src="getQuestionAnswerImage(q)!"
                  label="参考答案与解析配图"
                  :caption="`${q.question_number || `#${q.id}`} 参考答案与解析配图`"
                  variant="answer"
                  compact
                  @preview="(url, title) => lightbox.open(url, title)"
                />

                <div v-if="getQuestionTrap(q)" class="p-3.5 rounded-xl bg-amber-500/[0.06] border border-amber-500/20 text-amber-900 space-y-1">
                  <span class="font-bold block text-xs">【命题陷阱分析】</span>
                  <div class="leading-relaxed">
                    <FormulaRenderer :content="getQuestionTrap(q)" />
                  </div>
                </div>

                <p
                  v-if="!getQuestionAnswer(q) && !getQuestionAnalysis(q) && !getQuestionAnswerImage(q) && !getQuestionTrap(q)"
                  class="py-3 text-center text-xs text-apple-gray-400"
                >
                  本题暂未录入参考答案与解析
                </p>
              </template>
            </div>
          </GlassCard>
        </div>
      </div>
    </template>

    <!-- 未选状态占位 -->
    <div v-else class="flex-1 flex flex-col items-center justify-center p-8 text-center space-y-3">
      <div class="w-12 h-12 rounded-full bg-black/[0.04] flex items-center justify-center text-apple-gray-400">
        <svg class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.5">
          <path stroke-linecap="round" stroke-linejoin="round" d="M12 6.042A8.967 8.967 0 006 3.75c-1.052 0-2.062.18-3 .512v14.25A8.987 8.987 0 016 18c2.305 0 4.408.867 6 2.292m0-14.25a8.966 8.966 0 016-2.292c1.052 0 2.062.18 3 .512v14.25A8.987 8.987 0 0018 18a8.967 8.967 0 00-6 2.292m0-14.25v14.25" />
        </svg>
      </div>
      <div class="space-y-1">
        <h3 class="font-bold text-apple-gray-900 text-base tracking-tight">请在左侧或中栏选择考点</h3>
        <p class="text-sm text-apple-gray-500">宽屏大视野研读核心公式、出题人避坑警示与历年考查真题</p>
      </div>
    </div>

    <!-- 全站统一大图灯箱 -->
    <ImageLightbox :lightbox="lightbox" />
  </main>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import type { KnowledgePoint, Question } from '@/types'
import { paperLabel } from '@/utils/paper'
import { useFeedback } from '@/composables/useFeedback'
import { useImageLightbox } from '@/composables/useImageLightbox'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import GlassCard from '@/components/common/GlassCard.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import ImagePreviewCard from '@/components/common/ImagePreviewCard.vue'

defineProps<{
  activeMode: 'kp' | 'questions'
  activeKpDetail: KnowledgePoint | null
  selectedChapter: any | null
  selectedSubjectId: number | null
  currentChapterKpsCount: number
  currentKpIndex: number
  chapterQuestions: Question[]
  expandedQuestionIds: Set<number>
  loadingQuestionDetail: number | null
  visibleOnMobile: boolean
  getQuestionLink: (id: number) => any
  getQuestionAnswer: (q: Question) => string
  getQuestionAnalysis: (q: Question) => string
  getQuestionTrap: (q: Question) => string
  getQuestionDiagram: (q: Question) => string | null
  getQuestionAnswerImage: (q: Question) => string | null
}>()

const emit = defineEmits<{
  'navigate-kp': [step: number]
  'toggle-question-expand': [questionId: number]
  'back-to-kp': []
}>()

const { toast } = useFeedback()
const lightbox = useImageLightbox()
const copiedFormula = ref(false)
const kpScrollRef = ref<HTMLElement | null>(null)
const questionsScrollRef = ref<HTMLElement | null>(null)

function copyFormulas(text?: string) {
  if (!text) return
  navigator.clipboard
    .writeText(text)
    .then(() => {
      copiedFormula.value = true
      toast.success('公式 LaTeX 已复制到剪贴板')
      setTimeout(() => {
        copiedFormula.value = false
      }, 2000)
    })
    .catch(() => {
      toast.error('复制失败，请手动选中复制')
    })
}

function scrollToTop() {
  if (kpScrollRef.value) kpScrollRef.value.scrollTop = 0
  if (questionsScrollRef.value) questionsScrollRef.value.scrollTop = 0
}

defineExpose({ scrollToTop })
</script>
