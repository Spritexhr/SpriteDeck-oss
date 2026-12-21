<template>
  <div class="max-w-7xl mx-auto space-y-6">
    <!-- 顶部标题与搜索工具栏 -->
    <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
      <div>
        <h1 class="text-2xl font-bold text-apple-gray-900 tracking-tight font-display">
          历年真题库
        </h1>
        <p class="text-xs text-apple-gray-500 mt-1">
          收录历年专业课真题，支持学科章节检索、原卷切片对照与 LaTeX 公式推导
        </p>
      </div>

      <!-- 搜索框与即时查找 (Apple 胶囊输入框) -->
      <div class="flex items-center gap-2 w-full md:w-[420px]">
        <div class="relative flex-1">
          <input
            v-model="filters.search"
            @keyup.enter="handleSearch"
            type="text"
            placeholder="搜索题干、选项、解析、题号、考点..."
            class="apple-input apple-input-search w-full text-xs sm:text-sm"
          />
          <svg class="w-3.5 h-3.5 text-apple-gray-400 absolute left-3 top-2.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <button
            v-if="filters.search"
            @click="clearSearch"
            class="absolute right-2.5 top-2.5 text-apple-gray-400 hover:text-apple-gray-600 text-xs p-0.5 spring-press"
            title="清空搜索"
          >
            <svg class="w-3.5 h-3.5" viewBox="0 0 20 20" fill="currentColor">
              <path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
            </svg>
          </button>
        </div>
        <button
          @click="handleSearch"
          class="apple-btn-primary shrink-0"
        >
          查找
        </button>
        <button
          @click="refreshData"
          class="apple-btn-secondary shrink-0"
          title="强制拉取题库最新状态与参考答案"
        >
          <svg class="w-3.5 h-3.5" :class="loading ? 'animate-spin' : ''" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
          </svg>
          <span class="hidden sm:inline">刷新</span>
        </button>
      </div>
    </div>

    <!-- 筛选过滤栏 (Apple 毛玻璃面板) -->
    <GlassCard padding="sm" class="space-y-3">
      <div class="flex flex-wrap items-center gap-2.5">
        <!-- 科目过滤 -->
        <select
          v-model="filters.subject"
          @change="onSubjectChange"
          class="apple-select text-xs sm:text-sm"
        >
          <option value="">全部学科</option>
          <option v-for="s in subjectsList" :key="s.id" :value="s.id">
            {{ s.name }} ({{ s.question_count }}题)
          </option>
        </select>

        <!-- 章节二级联动过滤 -->
        <select
          v-model="filters.chapter"
          @change="handleSearch"
          class="apple-select text-xs sm:text-sm max-w-[200px]"
        >
          <option value="">{{ filters.subject ? '全部所属章节' : '全部章节 (先选学科)' }}</option>
          <option v-for="ch in availableChapters" :key="ch.id" :value="ch.id">
            {{ ch.parent_name ? `└─ ${ch.name}` : ch.name }}
          </option>
        </select>

        <!-- 先选科目，再选这一张卷的类别和卷次 -->
        <select
          v-model="filters.paper_category"
          @change="onCategoryChange"
          class="apple-select text-xs sm:text-sm max-w-[220px]"
        >
          <option value="">{{ filters.subject ? '全部试卷类别' : '全部试卷类别 (先选学科)' }}</option>
          <option v-for="name in availableCategories" :key="name" :value="name">{{ name }}</option>
        </select>

        <select
          v-model="filters.paper_sequence"
          @change="handleSearch"
          class="apple-select text-xs sm:text-sm font-mono"
        >
          <option value="">{{ filters.paper_category ? '全部卷次' : '全部卷次 (先选类别)' }}</option>
          <option v-for="paper in availableSequences" :key="paper.id" :value="paper.sequence">
            {{ sequenceOptionLabel(filters.paper_category, paper.sequence) }} ({{ paper.question_count }}题)
          </option>
        </select>

        <!-- 题型过滤 -->
        <select
          v-model="filters.type"
          @change="handleSearch"
          class="apple-select text-xs sm:text-sm"
        >
          <option value="">{{ filters.subject ? '全部所属题型' : '全部题型' }}</option>
          <option v-for="t in availableTypes" :key="t.code" :value="t.code">
            {{ t.name }} ({{ t.count }}题)
          </option>
        </select>

        <!-- 难度过滤 -->
        <select
          v-model="filters.difficulty"
          @change="handleSearch"
          class="apple-select text-xs sm:text-sm"
        >
          <option value="">全部难度</option>
          <option value="1">难度 1 (基础入门)</option>
          <option value="2">难度 2 (课后稳固)</option>
          <option value="3">难度 3 (历年常考)</option>
          <option value="4">难度 4 (综合拔高)</option>
          <option value="5">难度 5 (压轴突破)</option>
        </select>

        <!-- 排序方式 -->
        <select
          v-model="filters.order"
          @change="handleSearch"
          class="apple-select text-xs sm:text-sm"
        >
          <option value="-year">版本年由新到旧</option>
          <option value="year_asc">版本年由早到晚</option>
          <option value="difficulty_desc">难度由高到低</option>
          <option value="difficulty_asc">难度由低到高</option>
        </select>
      </div>

      <!-- 次级过滤开关 (原卷图/图表) 与快速重置 -->
      <div class="flex flex-wrap items-center justify-between gap-2.5 pt-2 border-t border-black/[0.05]">
        <div class="flex items-center gap-4">
          <label class="inline-flex items-center gap-2 cursor-pointer text-apple-gray-700 hover:text-apple-gray-900 select-none text-xs font-medium spring-press">
            <input
              type="checkbox"
              v-model="filters.has_raw_image"
              @change="handleSearch"
              class="rounded-md border-black/20 text-apple-blue focus:ring-apple-blue/20"
            />
            <span>仅看原卷切片</span>
          </label>

          <label class="inline-flex items-center gap-2 cursor-pointer text-apple-gray-700 hover:text-apple-gray-900 select-none text-xs font-medium spring-press">
            <input
              type="checkbox"
              v-model="filters.has_diagram"
              @change="handleSearch"
              class="rounded-md border-black/20 text-apple-blue focus:ring-apple-blue/20"
            />
            <span>含示意图/流程图</span>
          </label>
        </div>

        <div class="flex items-center gap-3 ml-auto">
          <span v-if="totalCount > 0" class="text-xs sm:text-sm text-apple-gray-600 font-medium">
            共找到 <b class="text-apple-gray-900 font-semibold">{{ totalCount }}</b> 道匹配题目
          </span>
          <button
            v-if="hasActiveFilters"
            @click="resetFilters"
            class="text-xs sm:text-sm text-apple-blue hover:text-apple-blue-hover font-semibold transition-colors spring-press"
          >
            重置筛选条件
          </button>
        </div>
      </div>
    </GlassCard>

    <!-- 题目列表卡片流 -->
    <div v-if="loading" class="space-y-4">
      <div v-for="i in 5" :key="i" class="h-36 rounded-2xl glass-card animate-pulse"></div>
    </div>

    <div v-else-if="questions.length === 0" class="p-16 text-center rounded-2xl glass-card flex flex-col items-center justify-center space-y-3">
      <div class="w-12 h-12 rounded-full bg-black/[0.04] flex items-center justify-center text-apple-gray-400">
        <svg class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.5">
          <path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
      </div>
      <div class="space-y-1">
        <h3 class="font-bold text-apple-gray-900 text-sm tracking-tight">未找到符合条件的真题</h3>
        <p class="text-xs text-apple-gray-500">尝试调整搜索词或重置上方筛选条件</p>
      </div>
      <button 
        @click="resetFilters" 
        class="mt-2 apple-btn-secondary"
      >
        清空筛选条件
      </button>
    </div>

    <div v-else class="space-y-4">
      <GlassCard
        v-for="q in questions"
        :key="q.id"
        :id="'question-card-' + q.id"
        padding="md"
        :class="[
          'space-y-3.5 transition-all duration-500',
          highlightedCardId === q.id ? 'ring-2 ring-apple-blue/70 shadow-apple-md ring-offset-2 scale-[1.005]' : ''
        ]"
      >
        <!-- 头部元信息栏 -->
        <div class="flex flex-wrap items-center justify-between gap-2.5 border-b border-black/[0.05] pb-3">
          <div class="flex flex-wrap items-center gap-2">
            <span
              @click="navigateToDetail(q.id)"
              class="font-bold text-sm sm:text-base text-apple-gray-900 hover:text-apple-blue tracking-tight font-mono cursor-pointer transition-colors"
              title="点击查看详细推导与解析"
            >
              {{ q.question_number || `#${q.id}` }}
            </span>
            <BadgeTag v-if="q.subject" variant="subject">{{ q.subject.name }}</BadgeTag>
            <BadgeTag v-if="paperLabel(q)" variant="year">{{ paperLabel(q) }}</BadgeTag>
            <BadgeTag variant="calc">{{ q.question_type_display }}</BadgeTag>
            <BadgeTag v-if="q.page" variant="neutral">P.{{ q.page }}</BadgeTag>
            <span v-if="q.score" class="text-xs sm:text-sm text-apple-gray-600 font-medium ml-1">
              分值: <b class="text-apple-gray-900 font-bold">{{ q.score }}</b> 分
            </span>
            <!-- 答案录入状态标识 -->
            <span
              v-if="q.has_answer || (q.answer && q.answer.trim()) || q.answer_image"
              class="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-700 text-xs font-semibold border border-emerald-500/20"
              title="本题已录入标准答案与解析"
            >
              ✓ 已录答案
            </span>
            <span
              v-else
              class="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-black/[0.03] text-apple-gray-400 text-xs font-medium border border-black/[0.06]"
              title="本题尚待补充参考答案"
            >
              ○ 待录答案
            </span>
          </div>

          <div class="flex items-center gap-3">
            <DifficultyStars :value="q.difficulty" />
            <button
              type="button"
              @click="navigateToDetail(q.id)"
              class="apple-btn-primary apple-btn-sm text-xs gap-1"
              title="点击进入全屏推导与解析详情页"
            >
              <span>推导解析</span>
              <span>→</span>
            </button>
          </div>
        </div>

        <!-- 题干与公式内容 (整块支持点击直达推导解析) -->
        <div class="grid grid-cols-1 md:grid-cols-4 gap-4 items-start">
          <div
            :class="q.raw_image ? 'md:col-span-3' : 'md:col-span-4'"
            class="space-y-3"
          >
            <!-- 题干正文 -->
            <div
              class="group cursor-pointer"
              @click="navigateToDetail(q.id)"
              title="点击查看详细推导与原卷解析"
            >
              <FormulaRenderer
                :content="q.content"
                class="text-sm sm:text-base text-apple-gray-900 group-hover:text-apple-blue font-normal leading-relaxed transition-colors"
              />
            </div>

            <!-- 题干示意图 / 流程图 -->
            <ImagePreviewCard
              v-if="q.image"
              :src="q.image"
              label="题干示意图 / 流程图"
              :caption="`${q.question_number || `#${q.id}`} 题干示意图`"
              variant="diagram"
              compact
              @preview="(url, title) => lightbox.open(url, title)"
            />

            <!-- 选择题选项预览 -->
            <div
              v-if="q.options && Object.keys(q.options).length > 0"
              class="pt-1 select-text"
              @click.stop
            >
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-2.5">
                <div
                  v-for="(val, key) in q.options"
                  :key="key"
                  class="flex items-start gap-2.5 p-2 sm:p-2.5 rounded-xl border transition-all text-xs sm:text-sm"
                  :class="[
                    isOptionCorrect(q, key)
                      ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-950 font-medium shadow-xs'
                      : 'bg-black/[0.02] border-black/[0.05] text-apple-gray-800 hover:bg-black/[0.04]'
                  ]"
                >
                  <span
                    class="w-6 h-6 rounded-lg font-bold flex items-center justify-center shrink-0 text-xs font-mono transition-colors"
                    :class="[
                      isOptionCorrect(q, key)
                        ? 'bg-emerald-600 text-white shadow-xs'
                        : 'bg-white border border-black/[0.08] text-apple-gray-900 shadow-xs'
                    ]"
                  >
                    {{ key }}
                  </span>
                  <FormulaRenderer :content="val" class="flex-1 pt-0.5 leading-relaxed break-words" />
                  <span
                    v-if="isOptionCorrect(q, key)"
                    class="text-xs font-semibold text-emerald-700 shrink-0 self-center px-1.5 py-0.5 rounded bg-emerald-500/20"
                  >
                    ✓ 正确
                  </span>
                </div>
              </div>
            </div>

            <!-- 解答/计算大题小问拆解预览 -->
            <div
              v-if="q.question_type !== 'CLOZE' && q.sub_questions && q.sub_questions.length > 0"
              class="pt-1.5 select-text space-y-1.5"
              @click.stop
            >
              <div
                v-for="(sub, idx) in q.sub_questions"
                :key="idx"
                class="flex items-start gap-2.5 p-2 sm:p-2.5 rounded-xl border border-black/[0.05] bg-black/[0.02] text-xs sm:text-sm text-apple-gray-800 leading-relaxed hover:bg-black/[0.035] transition-colors"
              >
                <span
                  class="px-1.5 py-0.5 rounded-md bg-white border border-black/[0.08] text-apple-gray-900 font-bold font-mono text-xs shrink-0 shadow-2xs"
                >
                  {{ formatSubQuestionNum(sub, idx) }}
                </span>
                <FormulaRenderer
                  :content="formatSubQuestionContent(sub)"
                  class="flex-1 pt-0.5 break-words"
                />
                <span
                  v-if="typeof sub === 'object' && sub !== null && (sub as any).score"
                  class="text-xs font-mono font-medium text-apple-gray-400 shrink-0 self-center"
                >
                  {{ (sub as any).score }} 分
                </span>
              </div>
            </div>
          </div>

          <!-- 原题扫描切片缩略图 (如果有) -->
          <div v-if="q.raw_image" class="md:col-span-1 flex flex-col items-center">
            <button
              type="button"
              @click.stop="lightbox.open(q.raw_image, `${q.question_number || `#${q.id}`} 原卷扫描切片`)"
              class="block group/img relative overflow-hidden rounded-xl border border-black/[0.08] bg-white p-1 shadow-xs spring-press cursor-zoom-in"
              title="点击放大查看原卷扫描切片"
            >
              <img :src="q.raw_image" class="max-h-24 object-contain group-hover/img:scale-105 transition-transform duration-300" alt="原卷扫描切片" />
              <div class="absolute inset-0 bg-black/40 backdrop-blur-xs opacity-0 group-hover/img:opacity-100 transition-opacity flex items-center justify-center text-white text-xs font-semibold">
                点击放大 ↗
              </div>
            </button>
            <span class="text-xs text-apple-gray-500 mt-1 font-medium">原卷扫描对照</span>
          </div>
        </div>

        <!-- 底部考点标签与所属章节 -->
        <div class="flex flex-wrap items-center justify-between gap-2 pt-2.5 border-t border-black/[0.05] text-xs sm:text-sm">
          <div class="flex flex-wrap items-center gap-1.5">
            <span class="text-apple-gray-500 font-medium">关联考点:</span>
            <span
              v-for="kp in q.knowledge_points"
              :key="kp.id"
              class="px-2.5 py-0.5 rounded-md bg-blue-500/10 text-apple-blue text-xs font-semibold border border-blue-500/20"
            >
              {{ kp.name }}
            </span>
            <span v-if="!q.knowledge_points?.length" class="text-apple-gray-400 text-xs">暂无考点标记</span>
          </div>

          <div v-if="q.chapter" class="text-apple-gray-500 text-xs sm:text-sm font-medium">
            归属章节: <span class="text-apple-gray-900 font-bold">{{ q.chapter.name }}</span>
          </div>
        </div>

        <!-- 列表卡片内折叠预览参考答案 (如果已录入答案) -->
        <div v-if="q.has_answer || (q.answer && q.answer.trim()) || q.answer_image" class="pt-2.5 border-t border-black/[0.05]">
          <button
            type="button"
            @click="toggleAnswerPreview(q.id)"
            class="text-xs font-semibold text-emerald-600 hover:text-emerald-700 flex items-center gap-1.5 spring-press transition-colors cursor-pointer select-none"
          >
            <span>{{ expandedAnswers[q.id] ? '▲ 收起参考答案' : '▼ 快速预览参考答案与推导' }}</span>
          </button>

          <!-- 展开的参考答案与解析内容 -->
          <div
            v-if="expandedAnswers[q.id]"
            class="mt-2.5 p-3.5 rounded-xl bg-emerald-500/[0.05] border border-emerald-500/20 space-y-2.5 text-xs sm:text-sm"
          >
            <div v-if="q.answer && q.answer.trim()" class="space-y-1">
              <span class="text-xs font-bold text-emerald-800 uppercase tracking-wider block">标准参考答案:</span>
              <FormulaRenderer :content="q.answer" class="text-apple-gray-900 leading-relaxed font-semibold" />
            </div>
            <div
              v-if="q.analysis"
              :class="q.answer && q.answer.trim() ? 'pt-2 border-t border-emerald-500/15' : ''"
              class="space-y-1"
            >
              <span class="text-xs font-bold text-apple-gray-600 uppercase tracking-wider block">推导突破口与解析:</span>
              <FormulaRenderer :content="q.analysis" class="text-apple-gray-800 leading-relaxed" />
            </div>
            <div
              v-if="q.answer_image"
              :class="(q.answer && q.answer.trim()) || q.analysis ? 'pt-2 border-t border-emerald-500/15' : ''"
            >
              <ImagePreviewCard
                :src="q.answer_image"
                label="参考答案与解析配图"
                :caption="`${q.question_number || `#${q.id}`} 参考答案与解析配图`"
                variant="answer"
                compact
                @preview="(url, title) => lightbox.open(url, title)"
              />
            </div>
          </div>
        </div>
      </GlassCard>
    </div>

    <!-- 分页导航 (Apple 风格居中药丸分页器) -->
    <div v-if="totalPages > 1" class="flex items-center justify-center gap-3 pt-6">
      <button
        :disabled="currentPage <= 1"
        @click="changePage(currentPage - 1)"
        class="apple-btn-secondary h-8 px-4 text-xs font-semibold disabled:opacity-40"
      >
        上一页
      </button>

      <span class="text-xs text-apple-gray-500 px-3 font-mono">
        {{ currentPage }} / {{ totalPages }} 页 (共 {{ totalCount }} 题)
      </span>

      <button
        :disabled="currentPage >= totalPages"
        @click="changePage(currentPage + 1)"
        class="apple-btn-secondary h-8 px-4 text-xs font-semibold disabled:opacity-40"
      >
        下一页
      </button>
    </div>

    <!-- 全站统一大图灯箱 -->
    <ImageLightbox :lightbox="lightbox" />
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onMounted, nextTick } from 'vue'
import { useRoute, useRouter, onBeforeRouteLeave } from 'vue-router'
import { api } from '@/api/client'
import { useQuestionsStore } from '@/stores/questions'
import type { Question, Chapter } from '@/types'
import { compareSequence, paperLabel, sequenceOptionLabel } from '@/utils/paper'
import { useImageLightbox } from '@/composables/useImageLightbox'
import GlassCard from '@/components/common/GlassCard.vue'
import BadgeTag from '@/components/common/BadgeTag.vue'
import DifficultyStars from '@/components/common/DifficultyStars.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import ImageLightbox from '@/components/common/ImageLightbox.vue'
import ImagePreviewCard from '@/components/common/ImagePreviewCard.vue'

const route = useRoute()
const router = useRouter()
const store = useQuestionsStore()
const lightbox = useImageLightbox()

const loading = ref(true)
const highlightedCardId = ref<number | null>(null)
const expandedAnswers = reactive<Record<number, boolean>>({})

function toggleAnswerPreview(id: number) {
  expandedAnswers[id] = !expandedAnswers[id]
}

function isOptionCorrect(q: Question, key: string | number): boolean {
  if (!expandedAnswers[q.id]) return false
  if (!q.answer) return false
  const ans = q.answer.trim().toUpperCase()
  const k = String(key).trim().toUpperCase()
  if (!ans || !k) return false
  if (ans === k) return true
  const cleanAns = ans.replace(/[^A-H]/g, '')
  if (k.length === 1 && cleanAns.includes(k)) {
    return true
  }
  return false
}

function formatSubQuestionNum(sub: any, idx: number): string {
  if (typeof sub === 'object' && sub !== null) {
    const rawNum = (sub.num || sub.number || '').trim()
    if (rawNum) {
      return rawNum.replace(/（/g, '(').replace(/）/g, ')')
    }
  }
  return `(${idx + 1})`
}

function formatSubQuestionContent(sub: any): string {
  let text = ''
  if (typeof sub === 'object' && sub !== null) {
    text = (sub.content || sub.stem || '').trim()
  } else {
    text = String(sub || '').trim()
  }
  // 去除内容开头与序号徽标重复的编号，例如 "（1）"、"(1)"、"1."、"1、"、"(Ⅰ)" 等
  return text.replace(/^(\([1-9一二三四五ⅠⅡⅢⅣⅤ]\)|（[1-9一二三四五ⅠⅡⅢⅣⅤ]）|[1-9]\.|[1-9]、)\s*/, '')
}

async function refreshData() {
  await fetchQuestions(currentPage.value, false)
}

// 响应式映射 store 状态 (确保多端与页面切换间状态完全持久)
const filters = store.filters
const currentPage = computed({
  get: () => store.currentPage,
  set: (val: number) => { store.currentPage = val }
})
const totalPages = computed(() => store.totalPages)
const totalCount = computed(() => store.totalCount)
const questions = computed(() => store.questions)

const subjectsList = computed(() => store.subjectsList)
const allChaptersList = computed(() => store.allChaptersList)
const papersList = computed(() => store.papersList)
const typesList = computed(() => store.typesList)

const availableChapters = computed(() => {
  if (!filters.subject) {
    return allChaptersList.value
  }
  const subId = Number(filters.subject)
  return allChaptersList.value.filter(c => c.subject_id === subId)
})

const subjectPapers = computed(() => {
  if (!filters.subject) return []
  const subjectId = Number(filters.subject)
  return papersList.value.filter(paper => paper.subject_id === subjectId)
})

const availableCategories = computed(() => {
  const names: string[] = []
  for (const paper of subjectPapers.value) {
    if (!names.includes(paper.category_name)) names.push(paper.category_name)
  }
  return names
})

const availableSequences = computed(() => {
  if (!filters.paper_category) return []
  return subjectPapers.value
    .filter(paper => paper.category_name === filters.paper_category)
    .slice()
    .sort((left, right) => compareSequence(left.sequence, right.sequence))
})

const availableTypes = computed(() => {
  if (!filters.subject) {
    const map = new Map<string, { code: string; name: string; count: number }>()
    for (const t of typesList.value) {
      if (map.has(t.code)) {
        map.get(t.code)!.count += (t.count || 0)
      } else {
        map.set(t.code, { code: t.code, name: t.name, count: t.count || 0 })
      }
    }
    return Array.from(map.values())
  }
  const subId = Number(filters.subject)
  return typesList.value.filter(t => t.subject_id === subId)
})


const hasActiveFilters = computed(() => {
  return !!(
    filters.search ||
    filters.subject ||
    filters.chapter ||
    filters.paper_category ||
    filters.paper_sequence ||
    filters.type ||
    filters.difficulty ||
    filters.order !== '-year' ||
    filters.has_raw_image ||
    filters.has_diagram
  )
})

function getMainContainer(): HTMLElement | null {
  return document.getElementById('main-scroll-container') || document.querySelector('main')
}

function saveScrollPosition() {
  const container = getMainContainer()
  if (container) {
    store.setScrollPosition(container.scrollTop)
  }
}

function navigateToDetail(questionId: number) {
  saveScrollPosition()
  store.setLastViewedId(questionId)
  const detailQuery: Record<string, any> = {}
  if (route.query.from) detailQuery.from = route.query.from
  if (route.query.subject) detailQuery.subject = route.query.subject
  if (route.query.chapter) detailQuery.chapter = route.query.chapter
  if (route.query.kp) detailQuery.kp = route.query.kp
  router.push({
    path: `/questions/${questionId}`,
    query: Object.keys(detailQuery).length > 0 ? detailQuery : undefined,
  })
}

onBeforeRouteLeave(() => {
  saveScrollPosition()
})

function syncUrlQuery() {
  const query: Record<string, string> = {}
  if (filters.search && filters.search.trim()) query.search = filters.search.trim()
  if (filters.subject) query.subject = String(filters.subject)
  if (filters.chapter) query.chapter = String(filters.chapter)
  if (filters.paper_category) query.paper_category = String(filters.paper_category)
  if (filters.paper_sequence) query.paper_sequence = String(filters.paper_sequence)
  if (filters.type) query.type = String(filters.type)
  if (filters.difficulty) query.difficulty = String(filters.difficulty)
  if (filters.order && filters.order !== '-year') query.order = String(filters.order)
  if (filters.has_raw_image) query.has_raw_image = '1'
  if (filters.has_diagram) query.has_diagram = '1'
  if (currentPage.value > 1) query.page = String(currentPage.value)

  const currentQuery = route.query
  const isSame =
    Object.keys(query).length === Object.keys(currentQuery).length &&
    Object.keys(query).every(key => String(query[key]) === String(currentQuery[key]))

  if (!isSame) {
    router.replace({ query }).catch(() => {})
  }
}

function loadFiltersFromRouteQuery(): boolean {
  const q = route.query
  let matched = false
  if (q.search !== undefined) { filters.search = String(q.search); matched = true }
  if (q.subject !== undefined) { filters.subject = String(q.subject); matched = true }
  if (q.chapter !== undefined) { filters.chapter = String(q.chapter); matched = true }
  if (q.paper_category !== undefined) { filters.paper_category = String(q.paper_category); matched = true }
  if (q.paper_sequence !== undefined) { filters.paper_sequence = String(q.paper_sequence); matched = true }
  if (q.type !== undefined) { filters.type = String(q.type); matched = true }
  if (q.difficulty !== undefined) { filters.difficulty = String(q.difficulty); matched = true }
  if (q.order !== undefined) { filters.order = String(q.order); matched = true }
  if (q.has_raw_image !== undefined) { filters.has_raw_image = q.has_raw_image === '1' || q.has_raw_image === 'true'; matched = true }
  if (q.has_diagram !== undefined) { filters.has_diagram = q.has_diagram === '1' || q.has_diagram === 'true'; matched = true }
  if (q.page !== undefined) {
    const p = parseInt(String(q.page), 10)
    if (!isNaN(p) && p > 0) {
      currentPage.value = p
      matched = true
    }
  }
  return matched
}

function restoreScrollPosition() {
  const targetScroll = store.scrollTop
  const lastId = store.lastViewedQuestionId

  if (lastId) {
    highlightedCardId.value = lastId
    setTimeout(() => {
      if (highlightedCardId.value === lastId) {
        highlightedCardId.value = null
      }
    }, 2500)
  }

  if (targetScroll <= 0 && !lastId) return

  const applyScroll = () => {
    const container = getMainContainer()
    if (!container) return

    if (targetScroll > 0) {
      container.scrollTop = targetScroll
    }

    if (lastId) {
      const card = document.getElementById(`question-card-${lastId}`)
      if (card) {
        const rect = card.getBoundingClientRect()
        const containerRect = container.getBoundingClientRect()
        if (rect.top < containerRect.top || rect.bottom > containerRect.bottom) {
          card.scrollIntoView({ block: 'center', behavior: 'smooth' })
        }
      }
    }
  }

  nextTick(applyScroll)
  setTimeout(applyScroll, 80)
  setTimeout(applyScroll, 280)
}

async function fetchMeta() {
  if (store.isMetaLoaded) return
  try {
    const meta = await api.getMeta()
    store.setMetaData(meta)
  } catch (e) {
    console.error('Failed to load filter metadata:', e)
  }
}

async function fetchQuestions(page = 1, scrollToTop = false) {
  try {
    loading.value = true
    currentPage.value = page
    const params: Record<string, any> = { page, page_size: 10 }
    if (filters.search.trim()) params.search = filters.search.trim()
    if (filters.subject) params.subject = filters.subject
    if (filters.chapter) params.chapter = filters.chapter
    if (filters.paper_category) params.paper_category = filters.paper_category
    if (filters.paper_sequence) params.paper_sequence = filters.paper_sequence
    if (filters.type) params.type = filters.type
    if (filters.difficulty) params.difficulty = filters.difficulty
    if (filters.order) params.order = filters.order
    if (filters.has_raw_image) params.has_raw_image = 1
    if (filters.has_diagram) params.has_diagram = 1

    const res = await api.getQuestions(params)
    store.setQuestionsData(res)

    if (scrollToTop) {
      const container = getMainContainer()
      if (container) {
        container.scrollTo({ top: 0, behavior: 'smooth' })
      }
    }
  } catch (e) {
    console.error('Failed to load questions:', e)
  } finally {
    loading.value = false
  }
}

function handleSearch() {
  currentPage.value = 1
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  syncUrlQuery()
  fetchQuestions(1, true)
}

function clearSearch() {
  filters.search = ''
  handleSearch()
}

function onCategoryChange() {
  if (!availableSequences.value.some(paper => paper.sequence === filters.paper_sequence)) {
    filters.paper_sequence = ''
  }
  handleSearch()
}

function onSubjectChange() {
  filters.chapter = ''
  filters.paper_category = ''
  filters.paper_sequence = ''
  if (filters.type) {
    const exists = availableTypes.value.some(t => t.code === filters.type)
    if (!exists) {
      filters.type = ''
    }
  }
  handleSearch()
}

function resetFilters() {
  store.resetFilters()
  syncUrlQuery()
  fetchQuestions(1, true)
}

function changePage(p: number) {
  currentPage.value = p
  store.setScrollPosition(0)
  store.setLastViewedId(null)
  syncUrlQuery()
  fetchQuestions(p, true)
}

onMounted(async () => {
  await fetchMeta()

  const hasQuery = loadFiltersFromRouteQuery()

  // 如果有明确的 URL 查询参数（例如从考点图谱带参数跳转而来），必须优先按 URL 查询参数重新拉取
  if (hasQuery) {
    await fetchQuestions(currentPage.value)
    syncUrlQuery()
    restoreScrollPosition()
  } else if (store.isInitialized && store.questions.length > 0) {
    // 纯返回且无新参数覆盖时，直接复用 store 已有数据实现零闪烁恢复
    loading.value = false
    syncUrlQuery()
    restoreScrollPosition()
  } else {
    // 首次载入或刷新页面
    await fetchQuestions(currentPage.value)
    syncUrlQuery()
    restoreScrollPosition()
  }
})
</script>
