<template>
  <section
    aria-label="错因复盘与避坑心得"
    class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl divide-y divide-border-subtle dark:divide-dark-border-subtle"
  >
    <!-- 上段：做题卡点与错因深度复盘 -->
    <div class="p-5 space-y-3">
      <div class="flex items-center justify-between gap-2">
        <div class="flex items-center gap-2 flex-wrap">
          <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">做题卡点与错因</h2>
          <span
            v-if="errorReasonDisplay"
            class="px-2 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-xs text-ink-secondary dark:text-dark-ink-secondary"
          >
            {{ errorReasonDisplay }}
          </span>
        </div>

        <button
          v-if="!editingDetail"
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2 rounded-md text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
          @click="$emit('start-edit', 'my_mistake_detail')"
        >
          <Pencil class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>编辑</span>
        </button>
      </div>

      <div v-if="!editingDetail" class="text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed overflow-x-auto">
        <FormulaRenderer v-if="mistakeDetail" :content="mistakeDetail" class="reflect-formula" />
        <p v-else class="text-xs text-ink-muted dark:text-dark-ink-muted">暂无做题卡点记录，点击右上角补充。</p>
      </div>

      <div v-else class="space-y-2">
        <textarea
          :value="draftDetail"
          rows="4"
          class="w-full p-3 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong text-sm text-ink-primary dark:text-dark-ink-primary focus:outline-none focus:border-accent dark:focus:border-accent-dark font-mono"
          placeholder="记录当时出错的步骤、概念盲区或计算疏忽..."
          @input="$emit('update:draftDetail', ($event.target as HTMLTextAreaElement).value)"
        ></textarea>
        <div class="flex items-center justify-end gap-2">
          <button
            type="button"
            class="h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
            @click="$emit('cancel-edit', 'my_mistake_detail')"
          >
            取消
          </button>
          <button
            type="button"
            :disabled="saving"
            class="h-8 px-3.5 rounded-lg border border-accent/40 dark:border-accent-dark/50 bg-accent-subtle dark:bg-accent-dark-subtle text-xs font-medium text-accent dark:text-accent-dark disabled:opacity-60 transition-colors"
            @click="$emit('save', 'my_mistake_detail')"
          >
            {{ saving ? '保存中...' : '保存反思' }}
          </button>
        </div>
      </div>
    </div>

    <!-- 下段：避坑心得与核心结论 -->
    <div class="p-5 space-y-3">
      <div class="flex items-center justify-between gap-2">
        <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">避坑心得与核心结论</h2>

        <button
          v-if="!editingTakeaway"
          type="button"
          class="inline-flex items-center gap-1 h-7 px-2 rounded-md text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
          @click="$emit('start-edit', 'takeaway_notes')"
        >
          <Pencil class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>编辑</span>
        </button>
      </div>

      <div v-if="!editingTakeaway" class="text-sm text-ink-primary dark:text-dark-ink-primary leading-relaxed overflow-x-auto">
        <FormulaRenderer v-if="takeawayNotes" :content="takeawayNotes" class="reflect-formula" />
        <p v-else class="text-xs text-ink-muted dark:text-dark-ink-muted">暂无避坑心得，点击右上角补充。</p>
      </div>

      <div v-else class="space-y-2">
        <textarea
          :value="draftTakeaway"
          rows="4"
          class="w-full p-3 rounded-lg bg-surface-canvas dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong text-sm text-ink-primary dark:text-dark-ink-primary focus:outline-none focus:border-accent dark:focus:border-accent-dark font-mono"
          placeholder="提炼下次遇到同类题时的检查动作或关键结论..."
          @input="$emit('update:draftTakeaway', ($event.target as HTMLTextAreaElement).value)"
        ></textarea>
        <div class="flex items-center justify-end gap-2">
          <button
            type="button"
            class="h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
            @click="$emit('cancel-edit', 'takeaway_notes')"
          >
            取消
          </button>
          <button
            type="button"
            :disabled="saving"
            class="h-8 px-3.5 rounded-lg border border-accent/40 dark:border-accent-dark/50 bg-accent-subtle dark:bg-accent-dark-subtle text-xs font-medium text-accent dark:text-accent-dark disabled:opacity-60 transition-colors"
            @click="$emit('save', 'takeaway_notes')"
          >
            {{ saving ? '保存中...' : '保存要诀' }}
          </button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { Pencil } from 'lucide-vue-next'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'

defineProps<{
  errorReasonDisplay: string
  mistakeDetail?: string
  takeawayNotes?: string
  editingDetail: boolean
  editingTakeaway: boolean
  draftDetail: string
  draftTakeaway: string
  saving: boolean
}>()

defineEmits<{
  'start-edit': [field: 'my_mistake_detail' | 'takeaway_notes']
  'cancel-edit': [field: 'my_mistake_detail' | 'takeaway_notes']
  save: [field: 'my_mistake_detail' | 'takeaway_notes']
  'update:draftDetail': [value: string]
  'update:draftTakeaway': [value: string]
}>()
</script>

<style scoped>
.reflect-formula :deep(p) {
  margin-bottom: 0.35rem;
}

.reflect-formula :deep(p:last-child) {
  margin-bottom: 0;
}
</style>
