<template>
  <div class="space-y-5">
    <!-- 正确答案与标准详细推导卡片 (自测模式折叠开关) -->
    <GlassCard padding="md" class="space-y-3.5">
      <div class="flex items-center justify-between border-b border-black/[0.05] pb-3">
        <div class="flex items-center gap-2">
          <span class="w-2 h-2 rounded-full bg-emerald-500"></span>
          <h3 class="text-sm font-bold text-apple-gray-900 tracking-tight">正确答案与推导解析</h3>
        </div>

        <button
          type="button"
          @click="showAnswer = !showAnswer"
          class="px-3 py-1 rounded-full text-xs font-semibold border transition-all spring-press flex items-center gap-1.5 shadow-xs"
          :class="showAnswer ? 'bg-black/[0.04] border-black/[0.08] text-apple-gray-700 hover:bg-black/[0.08]' : 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700 hover:bg-emerald-500/15'"
        >
          <span>{{ showAnswer ? '🙈 隐藏答案 (自测重做)' : '👁️ 显示完整解析' }}</span>
        </button>
      </div>

      <!-- 自测提示遮罩 -->
      <div v-if="!showAnswer" class="p-8 text-center bg-black/[0.02] border border-dashed border-black/[0.08] rounded-xl space-y-2">
        <span class="text-2xl">✍️</span>
        <h4 class="text-xs font-bold text-apple-gray-800">已开启复习自测模式</h4>
        <p class="text-[11px] text-apple-gray-500">请在草稿纸上独立闭卷演算该题，推导出结果后再点击上方展开核对答案！</p>
        <button
          type="button"
          @click="showAnswer = true"
          class="apple-btn-primary apple-btn-sm mt-1"
        >
          展开查看答案
        </button>
      </div>

      <!-- 答案正文 -->
      <div v-else class="space-y-4">
        <div v-if="mistake.question?.answer" class="p-3.5 rounded-xl bg-emerald-500/8 border border-emerald-500/15">
          <span class="text-xs font-bold text-emerald-800 block mb-1">【标准参考答案】</span>
          <FormulaRenderer :content="mistake.question.answer" class="text-sm text-emerald-950 font-medium" />
        </div>

        <div class="text-sm text-apple-gray-900 leading-relaxed space-y-3">
          <FormulaRenderer
            :content="mistake.custom_answer || mistake.question?.analysis || '暂无详细推导解析'"
            class="w-full"
          />
        </div>

        <div v-if="mistake.question?.answer_image" class="pt-1">
          <button
            type="button"
            @click="$emit('preview-image', mistake.question.answer_image, '参考答案配图')"
            class="group relative inline-block rounded-xl overflow-hidden border border-black/[0.08] bg-white p-1.5 shadow-xs hover:shadow-apple-md transition-all cursor-zoom-in"
          >
            <img
              :src="mistake.question.answer_image"
              alt="参考答案配图"
              class="max-h-56 object-contain rounded-lg"
            />
          </button>
        </div>
      </div>
    </GlassCard>

    <!-- 命题陷阱分析卡片 -->
    <GlassCard v-if="mistake.question?.trap_analysis" padding="md" class="space-y-3 border-amber-500/20 bg-amber-500/[0.02]">
      <div class="flex items-center gap-2 border-b border-amber-500/15 pb-2.5">
        <span class="w-2 h-2 rounded-full bg-amber-500"></span>
        <h3 class="text-sm font-bold text-amber-800 tracking-tight">命题陷阱与考场警示</h3>
      </div>
      <div class="text-sm text-apple-gray-900 leading-relaxed">
        <FormulaRenderer :content="mistake.question.trap_analysis" class="w-full" />
      </div>
    </GlassCard>

    <!-- 关联题库真题直达条 -->
    <div v-if="mistake.question" class="p-4 rounded-2xl bg-black/[0.02] border border-black/[0.05] flex items-center justify-between text-xs">
      <div class="flex items-center gap-2 text-apple-gray-600">
        <span>📚 关联题库题目:</span>
        <span class="font-bold text-apple-gray-900 font-mono">#{{ mistake.question.id }}</span>
        <span v-if="paperLabel(mistake.question)" class="text-apple-gray-500">({{ paperLabel(mistake.question) }})</span>
      </div>
      <router-link
        :to="`/questions/${mistake.question.id}`"
        class="apple-btn-secondary apple-btn-sm flex items-center gap-1"
      >
        <span>查看题库原卷题解</span>
        <span>→</span>
      </router-link>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import type { MistakeRecord } from '@/types'
import { paperLabel } from '@/utils/paper'
import GlassCard from '@/components/common/GlassCard.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'

const props = defineProps<{
  mistake: MistakeRecord
}>()

defineEmits<{
  'preview-image': [url: string, title: string]
}>()

const showAnswer = ref(false)

watch(
  () => props.mistake.id,
  () => {
    showAnswer.value = false
  }
)
</script>
