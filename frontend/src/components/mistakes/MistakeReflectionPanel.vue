<template>
  <div class="space-y-5">
    <!-- 做题卡点与错因深度复盘卡片 -->
    <GlassCard padding="md" class="space-y-3 border-rose-500/15 bg-rose-500/[0.02]">
      <div class="flex items-center justify-between border-b border-rose-500/15 pb-2.5">
        <div class="flex items-center gap-2">
          <span class="w-2 h-2 rounded-full bg-rose-500"></span>
          <h3 class="text-sm font-bold text-apple-red tracking-tight">做题卡点与错因深度复盘</h3>
          <BadgeTag variant="concept">{{ errorReasonDisplay }}</BadgeTag>
        </div>

        <button
          v-if="!editingDetail"
          type="button"
          @click="$emit('start-edit', 'my_mistake_detail')"
          class="text-xs text-apple-red hover:underline font-semibold spring-press flex items-center gap-1"
        >
          <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
          </svg>
          <span>编辑反思</span>
        </button>
      </div>

      <div v-if="!editingDetail" class="text-sm text-apple-gray-900 leading-relaxed">
        <FormulaRenderer v-if="mistakeDetail" :content="mistakeDetail" class="w-full" />
        <p v-else class="text-xs text-apple-gray-400 italic">暂无做题卡点详细记录，点击右上角补充</p>
      </div>

      <div v-else class="space-y-2 pt-1">
        <textarea
          :value="draftDetail"
          @input="$emit('update:draftDetail', ($event.target as HTMLTextAreaElement).value)"
          rows="4"
          class="w-full p-3 rounded-xl bg-white border border-rose-500/30 text-sm text-apple-gray-900 focus:outline-none focus:ring-2 focus:ring-rose-500/20 font-mono"
          placeholder="当时是怎么做错的？错在哪个代数步骤或几何盲区？"
        ></textarea>
        <div class="flex items-center justify-end gap-2">
          <button
            type="button"
            @click="$emit('cancel-edit', 'my_mistake_detail')"
            class="apple-btn-secondary px-3 py-1.5 text-xs font-semibold"
          >
            取消
          </button>
          <button
            type="button"
            @click="$emit('save', 'my_mistake_detail')"
            :disabled="saving"
            class="apple-btn-primary px-3.5 py-1.5 text-xs font-semibold !bg-apple-red hover:!bg-red-600"
          >
            {{ saving ? '保存中...' : '保存反思' }}
          </button>
        </div>
      </div>
    </GlassCard>

    <!-- 避坑心得与核心结论卡片 -->
    <GlassCard padding="md" class="space-y-3 border-blue-500/15 bg-blue-500/[0.02]">
      <div class="flex items-center justify-between border-b border-blue-500/15 pb-2.5">
        <div class="flex items-center gap-2">
          <span class="w-2 h-2 rounded-full bg-apple-blue"></span>
          <h3 class="text-sm font-bold text-apple-blue tracking-tight">避坑心得与核心结论</h3>
        </div>

        <button
          v-if="!editingTakeaway"
          type="button"
          @click="$emit('start-edit', 'takeaway_notes')"
          class="text-xs text-apple-blue hover:underline font-semibold spring-press flex items-center gap-1"
        >
          <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">
            <path stroke-linecap="round" stroke-linejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
          </svg>
          <span>编辑要诀</span>
        </button>
      </div>

      <div v-if="!editingTakeaway" class="text-sm text-apple-gray-900 leading-relaxed">
        <FormulaRenderer v-if="takeawayNotes" :content="takeawayNotes" class="w-full" />
        <p v-else class="text-xs text-apple-gray-400 italic">暂无避坑心得要诀，点击右上角补充</p>
      </div>

      <div v-else class="space-y-2 pt-1">
        <textarea
          :value="draftTakeaway"
          @input="$emit('update:draftTakeaway', ($event.target as HTMLTextAreaElement).value)"
          rows="4"
          class="w-full p-3 rounded-xl bg-white border border-blue-500/30 text-sm text-apple-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500/20 font-mono"
          placeholder="下次遇到同类考法时的第一思考反应是什么？提炼避坑口诀..."
        ></textarea>
        <div class="flex items-center justify-end gap-2">
          <button
            type="button"
            @click="$emit('cancel-edit', 'takeaway_notes')"
            class="apple-btn-secondary px-3 py-1.5 text-xs font-semibold"
          >
            取消
          </button>
          <button
            type="button"
            @click="$emit('save', 'takeaway_notes')"
            :disabled="saving"
            class="apple-btn-primary px-3.5 py-1.5 text-xs font-semibold"
          >
            {{ saving ? '保存中...' : '保存要诀' }}
          </button>
        </div>
      </div>
    </GlassCard>
  </div>
</template>

<script setup lang="ts">
import GlassCard from '@/components/common/GlassCard.vue'
import BadgeTag from '@/components/common/BadgeTag.vue'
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
