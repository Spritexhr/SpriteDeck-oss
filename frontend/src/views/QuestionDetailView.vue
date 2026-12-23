<template>
  <div class="max-w-7xl mx-auto space-y-6">
    <!-- 顶部返回与导航 -->
    <div class="flex items-center justify-between">
      <button
        type="button"
        @click="handleBack"
        class="apple-btn-secondary py-1.5 px-3.5 text-xs font-semibold gap-2"
      >
        <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
          <path stroke-linecap="round" stroke-linejoin="round" d="M10 19l-7-7m0 0l7-7m-7 7h18" />
        </svg>
        <span>{{ backButtonText }}</span>
      </button>

      <div v-if="question" class="flex items-center gap-2">
        <BadgeTag v-if="question.subject" variant="subject">{{ question.subject.name }}</BadgeTag>
        <BadgeTag v-if="paperLabel(question)" variant="year">{{ paperLabel(question) }}</BadgeTag>
        <BadgeTag variant="calc">{{ question.question_type_display }}</BadgeTag>
      </div>
    </div>

    <div v-if="loading" class="h-96 rounded-2xl glass-card animate-pulse"></div>

    <div v-else-if="!question" class="p-16 text-center rounded-2xl glass-card">
      <h3 class="text-sm font-bold text-apple-gray-800">未找到该题目</h3>
    </div>

    <!-- 主体双屏对照推导台 (Split-Screen Solver) -->
    <div v-else class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      <!-- 左侧分栏：原题扫描图与考情信息 (5 列，粘性停靠) -->
      <div class="lg:col-span-5 space-y-5 lg:sticky lg:top-20">
        <!-- 原卷高清扫描切片卡片 (Apple 毛玻璃卡片) -->
        <GlassCard padding="sm" class="space-y-3">
          <div class="flex items-center justify-between border-b border-black/[0.05] pb-2.5">
            <div class="flex items-center gap-2">
              <span class="w-1.5 h-1.5 rounded-full bg-apple-blue"></span>
              <span class="text-xs font-bold text-apple-gray-900 tracking-tight">原题原卷扫描切片</span>
            </div>
            <a
              v-if="question.raw_image"
              :href="question.raw_image"
              target="_blank"
              class="text-xs text-apple-blue hover:text-apple-blue-hover font-semibold transition-colors flex items-center gap-1 spring-press"
            >
              <span>查看高清大图</span>
              <span>↗</span>
            </a>
          </div>

          <div v-if="question.raw_image" class="rounded-xl overflow-hidden border border-black/[0.08] bg-white p-2 flex items-center justify-center shadow-inner">
            <img
              :src="question.raw_image"
              @click="lightbox.open(question.raw_image, '原题原卷扫描切片')"
              class="max-h-80 object-contain w-full rounded-lg cursor-zoom-in"
              alt="原题扫描切片"
              title="点击全屏放大查看"
            />
          </div>
          <div v-else class="p-8 text-center bg-black/[0.02] rounded-xl text-xs text-apple-gray-400">
            暂无原卷切片图
          </div>
        </GlassCard>

        <!-- 考情与考点元信息卡片 -->
        <GlassCard padding="sm" class="space-y-3 text-xs sm:text-sm">
          <h4 class="font-bold text-sm text-apple-gray-900 border-b border-black/[0.05] pb-2.5 tracking-tight flex items-center gap-2">
            <span class="w-1.5 h-1.5 rounded-full bg-apple-indigo"></span>
            考情与考点对齐
          </h4>
          <div class="grid grid-cols-2 gap-3.5">
            <div>
              <span class="text-apple-gray-500 font-medium">题号:</span>
              <span class="ml-1.5 font-bold text-apple-gray-900 font-mono">{{ question.question_number || `#${question.id}` }}</span>
            </div>
            <div>
              <span class="text-apple-gray-500 font-medium">分值:</span>
              <span class="ml-1.5 font-bold text-apple-gray-900 font-mono">{{ question.score }} 分</span>
            </div>
            <div>
              <span class="text-apple-gray-500 font-medium">难度:</span>
              <DifficultyStars :value="question.difficulty" class="ml-1.5 inline-block" />
            </div>
            <div>
              <span class="text-apple-gray-500 font-medium">页码:</span>
              <span class="ml-1.5 font-semibold text-apple-gray-800 font-mono">P.{{ question.page || '-' }}</span>
            </div>
          </div>

          <div class="pt-3 border-t border-black/[0.05] space-y-2">
            <span class="text-apple-gray-500 block font-medium">关联考点:</span>
            <div class="flex flex-wrap gap-1.5">
              <span
                v-for="kp in question.knowledge_points"
                :key="kp.id"
                class="px-2.5 py-1 rounded-lg bg-indigo-500/8 text-apple-indigo text-xs font-semibold border border-indigo-500/15"
              >
                {{ kp.name }} (重要度 {{ kp.importance }})
              </span>
            </div>
          </div>
        </GlassCard>
      </div>

      <!-- 右侧分栏：结构化题干、解析与避坑指南 (7 列) -->
      <div class="lg:col-span-7 space-y-5">
        <!-- 题干与选项卡片 -->
        <GlassCard padding="md" class="space-y-4">
          <div class="flex items-center justify-between border-b border-black/[0.05] pb-3">
            <h3 class="text-sm font-bold text-apple-gray-900 tracking-tight flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-apple-blue"></span>
              结构化题干
            </h3>
            <BadgeTag variant="calc">{{ question.question_type_display }}</BadgeTag>
          </div>

          <!-- 题干内容 -->
          <FormulaRenderer :content="question.content" class="text-base text-apple-gray-900 font-normal leading-relaxed" />

          <!-- 题干示意图 / 流程图 -->
          <ImagePreviewCard
            v-if="question.image"
            :src="question.image"
            label="题干示意图 / 流程图"
            :caption="`#${question.id} 题干示意图`"
            variant="diagram"
            @preview="(url, title) => lightbox.open(url, title)"
          />

          <!-- 选项 (选择题) -->
          <div v-if="question.options && Object.keys(question.options).length > 0" class="space-y-2.5 pt-2">
            <div
              v-for="(val, key) in question.options"
              :key="key"
              class="flex items-start gap-3 p-3 rounded-xl bg-black/[0.02] border border-black/[0.05] text-sm text-apple-gray-800 hover:bg-black/[0.04] transition-colors"
            >
              <span class="w-7 h-7 rounded-lg bg-white border border-black/[0.08] shadow-xs text-apple-gray-900 font-bold flex items-center justify-center shrink-0 text-xs font-mono">
                {{ key }}
              </span>
              <FormulaRenderer :content="val" class="flex-1 pt-0.5" />
            </div>
          </div>

          <!-- 小问列表 (计算解答大题) -->
          <div v-if="question.question_type !== 'CLOZE' && question.sub_questions && question.sub_questions.length > 0" class="space-y-2.5 pt-2">
            <span class="text-xs sm:text-sm font-bold text-apple-gray-800 block tracking-tight">小问拆解:</span>
            <div
              v-for="(sub, idx) in question.sub_questions"
              :key="idx"
              class="p-3 rounded-xl bg-black/[0.02] border border-black/[0.05] text-sm text-apple-gray-800"
            >
              <FormulaRenderer :content="typeof sub === 'object' && sub !== null ? `${(sub as any).num ? `${(sub as any).num} ` : `(${idx + 1}) `}${(sub as any).content || ''}` : `(${idx + 1}) ${sub}`" />
            </div>
          </div>
        </GlassCard>

        <!-- 标准答案与深度解析卡片 -->
        <GlassCard padding="md" class="space-y-5">
          <div class="flex items-center justify-between border-b border-black/[0.05] pb-3">
            <h3 class="text-sm sm:text-base font-bold text-apple-gray-900 tracking-tight flex items-center gap-2">
              <span class="w-2 h-2 rounded-full bg-apple-green"></span>
              参考答案与解析
            </h3>
            <span class="text-xs font-mono text-apple-gray-500 font-semibold px-2 py-0.5 rounded-md bg-black/[0.04]">
              题目 ID: #{{ question.id }}
            </span>
          </div>

          <div v-if="question.answer" class="space-y-2">
            <span class="text-xs sm:text-sm font-bold text-apple-gray-500 uppercase tracking-wider">标准答案:</span>
            <div class="p-4 rounded-xl bg-emerald-500/8 border border-emerald-500/20 text-apple-gray-900 text-sm font-semibold leading-relaxed">
              <FormulaRenderer :content="question.answer" />
            </div>
          </div>

          <div v-if="question.analysis" class="space-y-2 pt-2">
            <span class="text-xs sm:text-sm font-bold text-apple-gray-500 uppercase tracking-wider">详细解析与解题突破口:</span>
            <div class="p-4 rounded-xl bg-black/[0.02] border border-black/[0.05] text-apple-gray-800 text-sm leading-relaxed">
              <FormulaRenderer :content="question.analysis" />
            </div>
          </div>

          <!-- 参考答案与解析配图 -->
          <ImagePreviewCard
            v-if="question.answer_image"
            :src="question.answer_image"
            label="参考答案与解析配图"
            :caption="`#${question.id} 参考答案与解析配图`"
            variant="answer"
            class="pt-2"
            @preview="(url, title) => lightbox.open(url, title)"
          />

          <!-- 易错陷阱与警示 -->
          <div v-if="question.trap_analysis" class="space-y-2 pt-2">
            <span class="text-xs sm:text-sm font-bold text-amber-700 uppercase tracking-wider flex items-center gap-1.5">
              <span>⚠️</span>
              <span>命题陷阱与避坑建议:</span>
            </span>
            <div class="p-4 rounded-xl bg-amber-500/8 border border-amber-500/20 text-apple-gray-800 text-sm leading-relaxed">
              <FormulaRenderer :content="question.trap_analysis" />
            </div>
          </div>

          <!-- 暂无答案时的友好提示与 MCP 操作指引 -->
          <div v-if="!question.answer && !question.analysis && !question.trap_analysis && !question.answer_image" class="p-8 rounded-xl bg-black/[0.02] border border-dashed border-black/10 text-center space-y-2">
            <div class="w-8 h-8 rounded-full bg-black/[0.04] text-apple-gray-400 mx-auto flex items-center justify-center text-sm font-bold">?</div>
            <p class="text-xs sm:text-sm text-apple-gray-600 font-medium">本题暂未录入标准参考答案与解析</p>
            <p class="text-xs text-apple-gray-400">
              {{ edition.missingAnswerPromptPrefix }}<code class="font-mono bg-white px-1.5 py-0.5 rounded border border-black/10 text-apple-blue font-semibold">django_set_question_answer(question_id={{ question.id }}{{ question.paper ? `, paper_category='${question.paper.category_name}', paper_sequence='${question.paper.sequence}'` : '' }}, answer='...')</code>
            </p>
          </div>
        </GlassCard>
      </div>
    </div>

    <!-- 全站统一大图灯箱 -->
    <ImageLightbox :lightbox="lightbox" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '@/api/client'
import { useAuthStore } from '@/stores/auth'
import { getEditionCopy } from '@/config/edition'
import type { Question } from '@/types'
import { paperLabel } from '@/utils/paper'
import { useImageLightbox } from '@/composables/useImageLightbox'
import GlassCard from '@/components/common/GlassCard.vue'
import BadgeTag from '@/components/common/BadgeTag.vue'
import DifficultyStars from '@/components/common/DifficultyStars.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import ImagePreviewCard from '@/components/common/ImagePreviewCard.vue'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const edition = computed(() => getEditionCopy(authStore.isSingleUserMode))
const lightbox = useImageLightbox()
const loading = ref(true)
const question = ref<Question | null>(null)

const isFromKnowledgeTree = computed(() => route.query.from === 'tree')
const backButtonText = computed(() => (isFromKnowledgeTree.value ? '返回考点图谱' : '返回试卷库'))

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

async function fetchDetail() {
  try {
    loading.value = true
    const id = Number(route.params.id)
    if (!id || isNaN(id)) return
    question.value = await api.getQuestionDetail(id)
  } catch (e) {
    console.error('Failed to fetch question detail:', e)
  } finally {
    loading.value = false
  }
}

watch(
  () => route.params.id,
  (newId) => {
    if (newId) {
      const mainEl = document.getElementById('main-scroll-container') || document.querySelector('main')
      if (mainEl) {
        mainEl.scrollTop = 0
      }
      fetchDetail()
    }
  }
)

onMounted(() => {
  const mainEl = document.getElementById('main-scroll-container') || document.querySelector('main')
  if (mainEl) {
    mainEl.scrollTop = 0
  }
  fetchDetail()
})
</script>
