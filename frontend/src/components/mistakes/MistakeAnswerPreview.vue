<template>
  <div v-if="preview.hasAnswer" class="pt-2.5 border-t border-black/[0.05]">
    <button
      type="button"
      @click.stop="$emit('toggle')"
      class="text-xs font-semibold text-emerald-600 hover:text-emerald-700 flex items-center gap-1.5 spring-press transition-colors cursor-pointer select-none"
    >
      <span>{{ expanded ? '▲ 收起参考答案' : '▼ 快速预览参考答案与推导' }}</span>
    </button>

    <!-- 展开的参考答案、推导解析、陷阱警示与答案配图 -->
    <div
      v-if="expanded"
      @click.stop
      class="mt-2.5 p-3.5 rounded-xl bg-emerald-500/[0.05] border border-emerald-500/20 space-y-2.5 text-xs sm:text-sm select-text"
    >
      <!-- 标准参考答案 / 合并型自定义答案解析 -->
      <div v-if="preview.answer" class="space-y-1">
        <span class="text-xs font-bold text-emerald-800 uppercase tracking-wider block">
          {{ preview.answerLabel }}
        </span>
        <FormulaRenderer
          :content="preview.answer"
          class="text-apple-gray-900 leading-relaxed"
          :class="preview.isCombinedCustomAnswer ? 'font-normal' : 'font-semibold'"
        />
      </div>

      <!-- 推导突破口与解析 -->
      <div
        v-if="preview.analysis"
        :class="preview.answer ? 'pt-2 border-t border-emerald-500/15' : ''"
        class="space-y-1"
      >
        <span class="text-xs font-bold text-apple-gray-600 uppercase tracking-wider block">
          推导突破口与解析:
        </span>
        <FormulaRenderer
          :content="preview.analysis"
          class="text-apple-gray-800 leading-relaxed"
        />
      </div>

      <!-- 命题陷阱与避坑警示 -->
      <div
        v-if="preview.trapAnalysis"
        :class="(preview.answer || preview.analysis) ? 'pt-2 border-t border-emerald-500/15' : ''"
        class="space-y-1"
      >
        <span class="text-xs font-bold text-amber-700 uppercase tracking-wider flex items-center gap-1">
          <span>⚠️</span>
          <span>命题陷阱与避坑警示:</span>
        </span>
        <FormulaRenderer
          :content="preview.trapAnalysis"
          class="text-apple-gray-800 leading-relaxed"
        />
      </div>

      <!-- 参考答案配图 (点击调用父级灯箱放大查看) -->
      <div
        v-if="preview.answerImage"
        :class="(preview.answer || preview.analysis || preview.trapAnalysis) ? 'pt-2 border-t border-emerald-500/15' : ''"
        class="space-y-1.5"
      >
        <span class="text-xs font-bold text-emerald-800 uppercase tracking-wider block">
          参考答案配图:
        </span>
        <button
          type="button"
          @click="$emit('preview-image', preview.answerImage, '✅ 参考答案配图预览')"
          class="group/ansimg relative inline-block overflow-hidden rounded-xl border border-emerald-500/20 bg-white p-1 shadow-xs hover:shadow-apple-sm transition-all spring-press cursor-zoom-in"
          title="点击全屏放大查看参考答案配图"
        >
          <img
            :src="preview.answerImage"
            class="max-h-36 object-contain rounded-lg group-hover/ansimg:scale-[1.02] transition-transform duration-200"
            alt="参考答案配图"
          />
          <div class="absolute inset-0 bg-black/35 opacity-0 group-hover/ansimg:opacity-100 transition-opacity flex items-center justify-center text-white text-xs font-semibold">
            点击放大查看 ↗
          </div>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import type { MistakeAnswerPreview } from '@/utils/mistakeAnswer'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'

defineProps<{
  preview: MistakeAnswerPreview
  expanded: boolean
}>()

defineEmits<{
  (e: 'toggle'): void
  (e: 'preview-image', url: string, title: string): void
}>()
</script>
