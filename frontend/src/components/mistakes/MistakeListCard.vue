<template>
  <GlassCard
    :id="'mistake-card-' + item.id"
    padding="md"
    :class="[
      'space-y-3.5 transition-all duration-500',
      highlighted
        ? 'ring-2 ring-apple-blue/70 shadow-apple-md ring-offset-2 scale-[1.005]'
        : ''
    ]"
  >
    <!-- 顶部状态栏 -->
    <div class="flex flex-wrap items-center justify-between gap-2.5 border-b border-black/[0.05] pb-3">
      <div class="flex flex-wrap items-center gap-1.5">
        <BadgeTag v-if="item.week_label" variant="primary">📅 {{ item.week_label }}</BadgeTag>
        <BadgeTag variant="concept">{{ item.error_reason_type_display }}</BadgeTag>
        <BadgeTag v-if="item.is_this_week" variant="warning">本周新增</BadgeTag>
        <BadgeTag v-if="item.source || item.source_category" variant="neutral">
          {{ (item.source?.icon ? item.source.icon + ' ' : '') + (item.source?.name || item.source_category) }}
        </BadgeTag>
        <BadgeTag v-if="item.question?.subject || item.subject" variant="subject">
          {{ item.subject?.name || item.question?.subject?.name }}
        </BadgeTag>
        <BadgeTag v-if="paperLabel(item.question)" variant="year">{{ paperLabel(item.question) }}</BadgeTag>
        <BadgeTag
          v-if="item.custom_image"
          variant="primary"
          class="cursor-pointer spring-press"
          @click="$emit('preview-image', item.custom_image, '📸 错题拍照原图预览')"
          title="点击直接快速放大查看错题拍照原图"
        >
          📸 包含拍照原图
        </BadgeTag>

        <!-- 答案录入状态标识 -->
        <span
          v-if="answerPreview.hasAnswer"
          class="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-700 text-xs font-semibold border border-emerald-500/20"
          title="本题已录入参考答案与解析，可在卡片底部快速展开预览"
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

        <span class="text-xs sm:text-sm text-apple-gray-600 font-medium ml-1">
          掌握度: <span class="text-apple-gray-900 font-semibold">{{ item.mastery_level_display }}</span>
        </span>

        <span class="text-xs text-apple-gray-500 font-mono">
          (做错 {{ item.error_count }} 次 · 复习 {{ item.review_count }} 次)
        </span>
      </div>

      <div class="flex items-center gap-2">
        <button
          type="button"
          @click="$emit('toggle-star', item)"
          class="px-2.5 py-1 rounded-lg text-xs font-semibold transition-all flex items-center gap-1 spring-press"
          :class="item.is_starred ? 'text-amber-700 bg-amber-500/15 border border-amber-500/30' : 'text-apple-gray-600 hover:text-apple-gray-900 hover:bg-black/[0.04]'"
          title="重点星标关注"
        >
          <svg class="w-3.5 h-3.5" :fill="item.is_starred ? 'currentColor' : 'none'" viewBox="0 0 24 24" stroke="currentColor">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z" />
          </svg>
          <span>{{ item.is_starred ? '已标星' : '标星' }}</span>
        </button>

        <button
          type="button"
          @click="$emit('toggle-resolve', item)"
          class="px-3 py-1 rounded-full text-xs font-semibold shadow-apple-sm transition-all spring-press"
          :class="item.is_resolved ? 'bg-black/[0.06] text-apple-gray-700 hover:bg-black/[0.09]' : 'bg-apple-blue hover:bg-apple-blue-hover text-white'"
        >
          {{ item.is_resolved ? '已攻克' : '标记攻克' }}
        </button>
      </div>
    </div>

    <!-- 题干摘要与原图缩略图 -->
    <div class="flex flex-col sm:flex-row items-start justify-between gap-4">
      <div class="flex-1 space-y-2.5 min-w-0">
        <div
          @click="$emit('navigate-detail', item.id)"
          class="group block text-sm sm:text-base text-apple-gray-900 leading-relaxed font-normal hover:text-apple-blue transition-colors cursor-pointer"
          title="点击查看错题详情与原卷演算"
        >
          <span v-if="item.question?.question_number" class="font-bold text-apple-gray-800 mr-1.5 font-mono">
            [{{ item.question.question_number }}]
          </span>
          <FormulaRenderer
            :content="item.question ? item.question.content : item.custom_content"
            class="inline-block align-top w-full group-hover:text-apple-blue transition-colors"
          />
        </div>

        <!-- 关联选择题选项预览（展开参考答案时自动高亮正确项，收起时不剧透） -->
        <div
          v-if="item.question?.options && Object.keys(item.question.options).length > 0"
          class="pt-1 select-text"
          @click.stop
        >
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 sm:gap-2.5">
            <div
              v-for="(val, key) in item.question.options"
              :key="key"
              class="flex items-start gap-2.5 p-2 sm:p-2.5 rounded-xl border transition-all text-xs sm:text-sm"
              :class="[
                isOptionCorrect(key)
                  ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-950 font-medium shadow-xs'
                  : 'bg-black/[0.02] border-black/[0.05] text-apple-gray-800 hover:bg-black/[0.04]'
              ]"
            >
              <span
                class="w-6 h-6 rounded-lg font-bold flex items-center justify-center shrink-0 text-xs font-mono transition-colors"
                :class="[
                  isOptionCorrect(key)
                    ? 'bg-emerald-600 text-white shadow-xs'
                    : 'bg-white border border-black/[0.08] text-apple-gray-900 shadow-xs'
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

        <!-- 错因反思与做题卡点 -->
        <div v-if="item.my_mistake_detail || item.takeaway_notes" class="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
          <div v-if="item.my_mistake_detail" class="p-3.5 rounded-xl bg-black/[0.02] border border-black/[0.04] text-xs sm:text-sm space-y-1">
            <span class="font-bold text-apple-gray-900 block tracking-tight">做题卡点与错因</span>
            <FormulaRenderer :content="item.my_mistake_detail" class="text-apple-gray-800 leading-relaxed" />
          </div>

          <div v-if="item.takeaway_notes" class="p-3.5 rounded-xl bg-blue-500/5 border border-blue-500/10 text-xs sm:text-sm space-y-1">
            <span class="font-bold text-apple-blue block tracking-tight">避坑心得与核心结论</span>
            <FormulaRenderer :content="item.takeaway_notes" class="text-apple-gray-800 leading-relaxed" />
          </div>
        </div>
      </div>

      <!-- 右侧拍照原图缩略图 -->
      <div
        v-if="item.custom_image"
        @click="$emit('preview-image', item.custom_image, '📸 错题拍照原图预览')"
        class="relative group/img shrink-0 w-24 h-24 sm:w-28 sm:h-28 rounded-xl overflow-hidden border border-black/[0.08] bg-black/[0.02] p-1 cursor-zoom-in shadow-xs hover:shadow-apple-md transition-all spring-press select-none"
        title="点击快速放大查看错题拍照原图"
      >
        <img
          :src="item.custom_image"
          class="w-full h-full object-cover rounded-lg group-hover/img:scale-105 transition-transform duration-200"
          alt="错题拍照原图"
        />
        <div class="absolute inset-0 bg-black/40 opacity-0 group-hover/img:opacity-100 transition-opacity rounded-xl flex flex-col items-center justify-center text-white text-[10px] font-semibold gap-0.5 pointer-events-none">
          <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
          </svg>
          <span>放大原图</span>
        </div>
        <span class="absolute bottom-1 right-1 px-1.5 py-0.5 rounded bg-black/60 backdrop-blur-xs text-white text-[9px] font-mono leading-none">
          📸 手迹
        </span>
      </div>
    </div>

    <!-- 底部周度复盘状态与操作 -->
    <div class="flex flex-wrap items-center justify-between gap-3 pt-2.5 border-t border-black/[0.05] text-xs sm:text-sm">
      <div class="flex items-center gap-3 text-apple-gray-600">
        <span class="flex items-center gap-1 font-mono">
          <span class="text-apple-gray-500">录入:</span>
          <span class="text-apple-gray-800">{{ item.created_date || item.created_at }}</span>
        </span>
        <span class="text-black/10">•</span>
        <span class="flex items-center gap-1.5">
          <span class="text-apple-gray-500">攻坚状态:</span>
          <span v-if="item.is_resolved" class="inline-flex items-center gap-1 text-apple-green font-semibold">
            <span class="w-1.5 h-1.5 rounded-full bg-apple-green"></span>
            已彻底攻克
          </span>
          <span v-else class="inline-flex items-center gap-1 text-apple-orange font-semibold">
            <span class="w-1.5 h-1.5 rounded-full bg-apple-orange"></span>
            待周末复盘攻坚
          </span>
        </span>
      </div>

      <div class="flex items-center gap-2">
        <button
          type="button"
          @click="$emit('toggle-resolve', item)"
          class="apple-pill-btn font-semibold"
          :class="item.is_resolved ? 'bg-black/[0.06] text-apple-gray-700 hover:bg-black/[0.09]' : 'bg-apple-blue text-white hover:bg-apple-blue-hover'"
        >
          {{ item.is_resolved ? '移回待复盘' : '标记已攻克' }}
        </button>
        <router-link
          v-if="item.question"
          :to="`/questions/${item.question.id}`"
          class="apple-btn-secondary apple-btn-sm text-xs font-semibold"
        >
          真题推导 →
        </router-link>
        <button
          type="button"
          @click="$emit('navigate-detail', item.id)"
          class="apple-btn-primary apple-btn-sm text-xs font-semibold"
        >
          <span>{{ item.custom_image ? '📸 详情与原图' : '错题详情' }}</span>
          <span>→</span>
        </button>
      </div>
    </div>

    <!-- 列表卡片内折叠预览参考答案与推导 -->
    <MistakeAnswerPreview
      :preview="answerPreview"
      :expanded="answerExpanded"
      @toggle="$emit('toggle-answer', item.id)"
      @preview-image="(url, title) => $emit('preview-image', url, title)"
    />
  </GlassCard>
</template>

<script setup lang="ts">
import type { MistakeRecord } from '@/types'
import { paperLabel } from '@/utils/paper'
import {
  isMistakeOptionCorrect,
  type MistakeAnswerPreview as MistakeAnswerPreviewData,
} from '@/utils/mistakeAnswer'
import GlassCard from '@/components/common/GlassCard.vue'
import BadgeTag from '@/components/common/BadgeTag.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import MistakeAnswerPreview from '@/components/mistakes/MistakeAnswerPreview.vue'

const props = defineProps<{
  item: MistakeRecord
  highlighted: boolean
  answerPreview: MistakeAnswerPreviewData
  answerExpanded: boolean
}>()

defineEmits<{
  'toggle-star': [item: MistakeRecord]
  'toggle-resolve': [item: MistakeRecord]
  'navigate-detail': [id: number]
  'preview-image': [url?: string | null, title?: string]
  'toggle-answer': [id: number]
}>()

function isOptionCorrect(key: string | number): boolean {
  return isMistakeOptionCorrect(props.item, key, props.answerExpanded)
}
</script>
