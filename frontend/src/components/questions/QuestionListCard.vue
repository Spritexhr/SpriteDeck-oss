<template>
  <GlassCard
    :id="'question-card-' + question.id"
    padding="md"
    :class="[
      'space-y-3.5 transition-all duration-500',
      highlighted ? 'ring-2 ring-apple-blue/70 shadow-apple-md ring-offset-2 scale-[1.005]' : '',
    ]"
  >
    <!-- 头部元信息栏 -->
    <div class="flex flex-wrap items-center justify-between gap-2.5 border-b border-black/[0.05] pb-3">
      <div class="flex flex-wrap items-center gap-2">
        <span
          class="font-bold text-sm sm:text-base text-apple-gray-900 hover:text-apple-blue tracking-tight font-mono cursor-pointer transition-colors"
          title="点击查看详细推导与解析"
          @click="emit('navigate-detail', question.id)"
        >
          {{ question.question_number || `#${question.id}` }}
        </span>
        <BadgeTag v-if="question.subject" variant="subject">{{ question.subject.name }}</BadgeTag>
        <BadgeTag v-if="paperLabel(question)" variant="year">{{ paperLabel(question) }}</BadgeTag>
        <BadgeTag variant="calc">{{ question.question_type_display }}</BadgeTag>
        <BadgeTag v-if="question.page" variant="neutral">P.{{ question.page }}</BadgeTag>
        <span v-if="question.score" class="text-xs sm:text-sm text-apple-gray-600 font-medium ml-1">
          分值: <b class="text-apple-gray-900 font-bold">{{ question.score }}</b> 分
        </span>
        <!-- 答案录入状态标识 -->
        <span
          v-if="hasAnswer"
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
        <DifficultyStars :value="question.difficulty" />
        <button
          type="button"
          class="apple-btn-primary apple-btn-sm text-xs gap-1"
          title="点击进入全屏推导与解析详情页"
          @click="emit('navigate-detail', question.id)"
        >
          <span>推导解析</span>
          <span>→</span>
        </button>
      </div>
    </div>

    <!-- 题干与公式内容 -->
    <div class="grid grid-cols-1 md:grid-cols-4 gap-4 items-start">
      <div
        :class="question.raw_image ? 'md:col-span-3' : 'md:col-span-4'"
        class="space-y-3"
      >
        <div
          class="group cursor-pointer"
          title="点击查看详细推导与原卷解析"
          @click="emit('navigate-detail', question.id)"
        >
          <FormulaRenderer
            :content="question.content"
            class="text-sm sm:text-base text-apple-gray-900 group-hover:text-apple-blue font-normal leading-relaxed transition-colors"
          />
        </div>

        <!-- 题干示意图 / 流程图 -->
        <ImagePreviewCard
          v-if="question.image"
          :src="question.image"
          label="题干示意图 / 流程图"
          :caption="`${question.question_number || `#${question.id}`} 题干示意图`"
          variant="diagram"
          compact
          @preview="(url, title) => emit('preview-image', url, title)"
        />

        <!-- 选择题选项预览 -->
        <div
          v-if="question.options && Object.keys(question.options).length > 0"
          class="pt-1 select-text"
          @click.stop
        >
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-2.5">
            <div
              v-for="(val, key) in question.options"
              :key="key"
              class="flex items-start gap-2.5 p-2 sm:p-2.5 rounded-xl border transition-all text-xs sm:text-sm"
              :class="[
                isOptionCorrect(key)
                  ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-950 font-medium shadow-xs'
                  : 'bg-black/[0.02] border-black/[0.05] text-apple-gray-800 hover:bg-black/[0.04]',
              ]"
            >
              <span
                class="w-6 h-6 rounded-lg font-bold flex items-center justify-center shrink-0 text-xs font-mono transition-colors"
                :class="[
                  isOptionCorrect(key)
                    ? 'bg-emerald-600 text-white shadow-xs'
                    : 'bg-white border border-black/[0.08] text-apple-gray-900 shadow-xs',
                ]"
              >
                {{ key }}
              </span>
              <FormulaRenderer :content="val" class="flex-1 pt-0.5 leading-relaxed break-words" />
              <span
                v-if="isOptionCorrect(key)"
                class="text-xs font-semibold text-emerald-700 shrink-0 self-center px-1.5 py-0.5 rounded bg-emerald-500/20"
              >
                ✓ 正确
              </span>
            </div>
          </div>
        </div>

        <!-- 解答/计算大题小问拆解预览 -->
        <div
          v-if="question.question_type !== 'CLOZE' && question.sub_questions && question.sub_questions.length > 0"
          class="pt-1.5 select-text space-y-1.5"
          @click.stop
        >
          <div
            v-for="(sub, idx) in question.sub_questions"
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

      <!-- 原题扫描切片缩略图 -->
      <div v-if="question.raw_image" class="md:col-span-1 flex flex-col items-center">
        <button
          type="button"
          class="block group/img relative overflow-hidden rounded-xl border border-black/[0.08] bg-white p-1 shadow-xs spring-press cursor-zoom-in"
          title="点击放大查看原卷扫描切片"
          @click.stop="emit('preview-image', question.raw_image, `${question.question_number || `#${question.id}`} 原卷扫描切片`)"
        >
          <img
            :src="question.raw_image"
            class="max-h-24 object-contain group-hover/img:scale-105 transition-transform duration-300"
            alt="原卷扫描切片"
          />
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
          v-for="kp in question.knowledge_points"
          :key="kp.id"
          class="px-2.5 py-0.5 rounded-md bg-blue-500/10 text-apple-blue text-xs font-semibold border border-blue-500/20"
        >
          {{ kp.name }}
        </span>
        <span v-if="!question.knowledge_points?.length" class="text-apple-gray-400 text-xs">暂无考点标记</span>
      </div>

      <div v-if="question.chapter" class="text-apple-gray-500 text-xs sm:text-sm font-medium">
        归属章节: <span class="text-apple-gray-900 font-bold">{{ question.chapter.name }}</span>
      </div>
    </div>

    <!-- 列表卡片内折叠预览参考答案 -->
    <div v-if="hasAnswer" class="pt-2.5 border-t border-black/[0.05]">
      <button
        type="button"
        class="text-xs font-semibold text-emerald-600 hover:text-emerald-700 flex items-center gap-1.5 spring-press transition-colors cursor-pointer select-none"
        @click="emit('toggle-answer', question.id)"
      >
        <span>{{ answerExpanded ? '▲ 收起参考答案' : '▼ 快速预览参考答案与推导' }}</span>
      </button>

      <div
        v-if="answerExpanded"
        class="mt-2.5 p-3.5 rounded-xl bg-emerald-500/[0.05] border border-emerald-500/20 space-y-2.5 text-xs sm:text-sm"
      >
        <div v-if="question.answer && question.answer.trim()" class="space-y-1">
          <span class="text-xs font-bold text-emerald-800 uppercase tracking-wider block">标准参考答案:</span>
          <FormulaRenderer :content="question.answer" class="text-apple-gray-900 leading-relaxed font-semibold" />
        </div>
        <div
          v-if="question.analysis"
          :class="question.answer && question.answer.trim() ? 'pt-2 border-t border-emerald-500/15' : ''"
          class="space-y-1"
        >
          <span class="text-xs font-bold text-apple-gray-600 uppercase tracking-wider block">推导突破口与解析:</span>
          <FormulaRenderer :content="question.analysis" class="text-apple-gray-800 leading-relaxed" />
        </div>
        <div
          v-if="question.answer_image"
          :class="(question.answer && question.answer.trim()) || question.analysis ? 'pt-2 border-t border-emerald-500/15' : ''"
        >
          <ImagePreviewCard
            :src="question.answer_image"
            label="参考答案与解析配图"
            :caption="`${question.question_number || `#${question.id}`} 参考答案与解析配图`"
            variant="answer"
            compact
            @preview="(url, title) => emit('preview-image', url, title)"
          />
        </div>
      </div>
    </div>
  </GlassCard>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { Question } from '@/types'
import { paperLabel } from '@/utils/paper'
import GlassCard from '@/components/common/GlassCard.vue'
import BadgeTag from '@/components/common/BadgeTag.vue'
import DifficultyStars from '@/components/common/DifficultyStars.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import ImagePreviewCard from '@/components/common/ImagePreviewCard.vue'

const props = defineProps<{
  question: Question
  highlighted: boolean
  answerExpanded: boolean
}>()

const emit = defineEmits<{
  'navigate-detail': [id: number]
  'toggle-answer': [id: number]
  'preview-image': [url: string, title: string]
}>()

const hasAnswer = computed(() =>
  Boolean(props.question.has_answer || (props.question.answer && props.question.answer.trim()) || props.question.answer_image),
)

function isOptionCorrect(key: string | number): boolean {
  if (!props.answerExpanded) return false
  if (!props.question.answer) return false
  const ans = props.question.answer.trim().toUpperCase()
  const k = String(key).trim().toUpperCase()
  if (!ans || !k) return false
  if (ans === k) return true
  const cleanAns = ans.replace(/[^A-H]/g, '')
  return k.length === 1 && cleanAns.includes(k)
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
  return text.replace(/^(\([1-9一二三四五ⅠⅡⅢⅣⅤ]\)|（[1-9一二三四五ⅠⅡⅢⅣⅤ]）|[1-9]\.|[1-9]、)\s*/, '')
}
</script>
