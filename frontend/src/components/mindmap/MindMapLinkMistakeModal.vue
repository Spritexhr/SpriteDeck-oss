<template>
  <!-- 连接新错题模态弹窗 (基于统一 AppModal 原语，Claude Warm Paper 双模) -->
  <AppModal
    :model-value="modelValue"
    max-width="xl"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <h3 class="font-serif font-medium text-lg text-ink-primary dark:text-dark-ink-primary tracking-tight flex items-center gap-1 flex-wrap">
        <span>为板块「</span>
        <FormulaRenderer :content="nodeTitle" :auto-normalize-bare-math="true" />
        <span>」连接错题</span>
      </h3>
      <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary mt-0.5">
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
          class="apple-input apple-input-search w-full text-sm"
        />
        <Search
          class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
          :stroke-width="1.5"
          aria-hidden="true"
        />
      </div>

      <!-- 错题候选列表 -->
      <div class="space-y-2 min-h-[260px] max-h-[380px] overflow-y-auto pr-1">
        <div v-if="candidateLoading" class="py-12 text-center text-xs text-ink-muted dark:text-dark-ink-muted">
          正在加载错题候选...
        </div>
        <div v-else-if="candidateList.length === 0" class="py-12 text-center text-xs text-ink-secondary dark:text-dark-ink-secondary">
          未找到匹配的错题记录
        </div>
        <div
          v-for="cand in candidateList"
          :key="cand.id"
          class="p-3 rounded-lg border transition-colors flex items-center justify-between gap-3 text-xs"
          :class="cand.is_linked
            ? 'bg-status-mounted-bg/60 dark:bg-dark-status-mounted-bg border-status-mounted-border dark:border-dark-status-mounted-border'
            : 'bg-surface-card dark:bg-dark-surface-card hover:border-border-strong dark:hover:border-dark-border-strong border-border-subtle dark:border-dark-border-subtle'"
        >
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-1.5 mb-1.5 flex-wrap">
              <span class="font-mono text-ink-muted dark:text-dark-ink-muted font-medium tabular-nums">#{{ cand.id }}</span>
              <span class="px-1.5 py-0.5 rounded font-medium text-[11px]" :class="getMasteryBadgeClass(cand.mastery_level)">
                {{ cand.mastery_level }}星
              </span>
              <span class="px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary text-[11px]">
                {{ stripLeadingEmoji(cand.error_reason_type_display) }}
              </span>
              <span
                v-if="candidatePaperLabel(cand)"
                class="px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary border border-border-subtle dark:border-dark-border-subtle text-[11px]"
              >
                {{ candidatePaperLabel(cand) }}
              </span>
            </div>
            <div class="text-ink-primary dark:text-dark-ink-primary line-clamp-2 leading-relaxed font-sans">
              <FormulaRenderer :content="cand.preview" />
            </div>
          </div>

          <button
            type="button"
            @click="emit('toggle-link', cand)"
            class="shrink-0 px-3 py-1.5 rounded-lg font-medium text-xs transition-colors spring-press"
            :class="cand.is_linked
              ? 'bg-danger-bg dark:bg-dark-danger-bg hover:opacity-85 text-danger-text dark:text-dark-danger-text border border-danger-text/20 dark:border-dark-danger-text/25'
              : 'bg-ink-primary hover:bg-btn-primary-hover text-surface-canvas dark:bg-dark-ink-primary dark:hover:bg-dark-btn-primary-hover dark:text-dark-surface-sidebar'"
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
import { Search } from 'lucide-vue-next'
import type { MindMapCandidateMistake } from '@/types'
import { candidatePaperLabel, getMasteryBadgeClass } from '@/utils/mindmapFormat'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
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
