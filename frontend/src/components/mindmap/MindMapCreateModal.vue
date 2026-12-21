<template>
  <!-- 「新建思维导图」模态弹窗 (基于统一 AppModal 原语) -->
  <AppModal
    :model-value="modelValue"
    title="新建思维导图"
    subtitle="创建独立的知识梳理与错题连接专题导图"
    max-width="lg"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="space-y-3.5 text-xs select-none">
      <!-- 导图标题 -->
      <div class="space-y-1">
        <label class="font-bold text-apple-gray-700">
          导图名称 <span class="text-rose-500">*</span>
        </label>
        <input
          v-model="form.title"
          type="text"
          placeholder="如: 多元函数微分学专项攻坚、流体流动核心推导"
          class="apple-input text-xs"
        />
      </div>

      <!-- 所属学科 -->
      <div class="space-y-1">
        <label class="font-bold text-apple-gray-700">所属学科 (可选)</label>
        <select
          v-model="form.subject_id"
          @change="emit('subject-change', form.subject_id)"
          class="apple-select text-xs"
        >
          <option :value="null">未指定 (通用跨学科)</option>
          <option v-for="s in subjectsList" :key="s.id" :value="s.id">
            {{ s.name }}
          </option>
        </select>
      </div>

      <!-- 初始化方式 -->
      <div class="space-y-1">
        <label class="font-bold text-apple-gray-700">初始骨架板块</label>
        <div class="grid grid-cols-2 gap-2">
          <button
            type="button"
            @click="form.init_mode = 'blank'"
            class="p-2.5 rounded-xl border text-left transition-all spring-press"
            :class="form.init_mode === 'blank' ? 'border-apple-blue bg-apple-blue/[0.06] text-apple-blue font-bold shadow-xs' : 'border-black/[0.08] text-apple-gray-600 hover:bg-black/[0.02]'"
          >
            <div class="font-bold text-xs">空白导图</div>
            <div class="text-[10px] text-apple-gray-500 mt-0.5">内置概念/通法/陷阱 3 大基础板块</div>
          </button>

          <button
            type="button"
            @click="form.init_mode = 'from_chapter'"
            class="p-2.5 rounded-xl border text-left transition-all spring-press"
            :class="form.init_mode === 'from_chapter' ? 'border-apple-blue bg-apple-blue/[0.06] text-apple-blue font-bold shadow-xs' : 'border-black/[0.08] text-apple-gray-600 hover:bg-black/[0.02]'"
          >
            <div class="font-bold text-xs">从考纲章节导入</div>
            <div class="text-[10px] text-apple-gray-500 mt-0.5">快速复制指定章节的所有考点为骨架</div>
          </button>
        </div>
      </div>

      <!-- 若选择从章节导入，选择章节 -->
      <div v-if="form.init_mode === 'from_chapter'" class="space-y-1">
        <label class="font-bold text-apple-gray-700">选择要导入的基础章节</label>
        <select v-model="form.chapter_id" class="apple-select text-xs">
          <option :value="null">请选择章节...</option>
          <option v-for="ch in availableChapters" :key="ch.id" :value="ch.id">
            {{ ch.name }}
          </option>
        </select>
      </div>

      <!-- 说明与目标 -->
      <div class="space-y-1">
        <label class="font-bold text-apple-gray-700">梳理目标与备注 (可选)</label>
        <textarea
          v-model="form.description"
          rows="2"
          placeholder="记录本专题的核心攻坚思路与复习目标..."
          class="w-full p-2.5 rounded-xl bg-black/[0.03] border border-black/[0.08] text-xs text-apple-gray-900 focus:outline-none focus:ring-2 focus:ring-apple-blue/20 focus:border-apple-blue focus:bg-white transition-all resize-none"
        ></textarea>
      </div>
    </div>

    <template #footer>
      <AppButton variant="secondary" size="sm" @click="emit('update:modelValue', false)">
        取消
      </AppButton>
      <AppButton
        variant="primary"
        size="sm"
        :loading="isCreating"
        :disabled="!form.title.trim()"
        @click="emit('submit')"
      >
        {{ isCreating ? '创建中...' : '立即创建' }}
      </AppButton>
    </template>
  </AppModal>
</template>

<script setup lang="ts">
import AppModal from '@/components/common/AppModal.vue'
import AppButton from '@/components/common/AppButton.vue'

export interface NewMindMapForm {
  title: string
  subject_id: number | null
  description: string
  init_mode: 'blank' | 'from_chapter'
  chapter_id: number | null
}

defineProps<{
  modelValue: boolean
  form: NewMindMapForm
  subjectsList: Array<{ id: number; name: string }>
  availableChapters: Array<{ id: number; name: string }>
  isCreating: boolean
}>()

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  'subject-change': [subjectId: number | null]
  submit: []
}>()
</script>
