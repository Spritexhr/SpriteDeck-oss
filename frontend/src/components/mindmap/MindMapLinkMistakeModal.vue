<template>
  <!-- 连接新错题模态弹窗 (基于统一 AppModal 原语) -->
  <AppModal
    :model-value="modelValue"
    max-width="xl"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <h3 class="font-bold text-base text-apple-gray-900 tracking-tight flex items-center gap-1 flex-wrap">
        <span>为板块「</span>
        <FormulaRenderer :content="nodeTitle" :auto-normalize-bare-math="true" />
        <span>」连接错题</span>
      </h3>
      <p class="text-xs text-apple-gray-500 mt-0.5">
        挑选错题与该板块建立脉络关联
      </p>
    </template>

    <div class="space-y-4">
      <!-- 搜索框 -->
      <div class="relative">
        <input
          :value="candidateSearch"
          @input="emit('update:candidateSearch', ($event.target as HTMLInputElement).value)"
          type="text"
          placeholder="搜索错题题干、考法或错因..."
          class="apple-input apple-input-search text-xs"
        />
        <svg class="w-3.5 h-3.5 text-apple-gray-400 absolute left-3 top-2.5 pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
        </svg>
      </div>

      <!-- 错题候选列表 -->
      <div class="space-y-2 min-h-[260px] max-h-[380px] overflow-y-auto pr-1">
        <div v-if="candidateLoading" class="py-12 text-center text-xs text-apple-gray-400">
          正在加载错题候选...
        </div>
        <div v-else-if="candidateList.length === 0" class="py-12 text-center text-xs text-apple-gray-500">
          未找到匹配的错题记录
        </div>
        <div
          v-for="cand in candidateList"
          :key="cand.id"
          class="p-3 rounded-xl border transition-all flex items-center justify-between gap-3 text-xs"
          :class="cand.is_linked ? 'bg-emerald-500/[0.04] border-emerald-500/20' : 'bg-white hover:bg-black/[0.02] border-black/[0.06]'"
        >
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-1.5 mb-1 flex-wrap">
              <span class="font-mono text-apple-gray-400 font-semibold">#{{ cand.id }}</span>
              <span class="px-1.5 py-0.2 rounded font-semibold text-[10px]" :class="getMasteryBadgeClass(cand.mastery_level)">
                {{ cand.mastery_level }}星
              </span>
              <span class="px-1.5 py-0.2 rounded bg-black/[0.04] text-apple-gray-600 text-[10px]">
                {{ cand.error_reason_type_display }}
              </span>
              <span v-if="candidatePaperLabel(cand)" class="px-1.5 py-0.2 rounded bg-indigo-500/10 text-indigo-700 text-[10px]">
                {{ candidatePaperLabel(cand) }}
              </span>
            </div>
            <div class="text-apple-gray-800 line-clamp-2 leading-relaxed font-sans">
              <FormulaRenderer :content="cand.preview" />
            </div>
          </div>

          <button
            type="button"
            @click="emit('toggle-link', cand)"
            class="shrink-0 px-3 py-1.5 rounded-xl font-semibold text-xs transition-all spring-press"
            :class="cand.is_linked
              ? 'bg-rose-500/10 hover:bg-rose-500/20 text-rose-600 border border-rose-500/20'
              : 'bg-apple-blue text-white hover:bg-apple-blue-hover shadow-xs'"
          >
            {{ cand.is_linked ? '解除' : '连接' }}
          </button>
        </div>
      </div>
    </div>

    <template #footer>
      <AppButton variant="secondary" size="sm" @click="emit('update:modelValue', false)">
        完成
      </AppButton>
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import type { MindMapCandidateMistake } from '@/types'
import { candidatePaperLabel, getMasteryBadgeClass } from '@/utils/mindmapFormat'
import AppModal from '@/components/common/AppModal.vue'
import AppButton from '@/components/common/AppButton.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'

defineProps<{
  modelValue: boolean
  nodeTitle: string
  candidateSearch: string
  candidateLoading: boolean
  candidateList: MindMapCandidateMistake[]
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  'update:candidateSearch': [value: string]
  'toggle-link': [candidate: MindMapCandidateMistake]
}>()
</script>
