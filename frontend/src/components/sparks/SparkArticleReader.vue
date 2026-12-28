<template>
  <div class="max-w-[820px] mx-auto space-y-5 pb-14">
    <!-- 顶部返回面包屑与操作条 -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2 min-w-0 text-xs">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset font-medium text-ink-primary dark:text-dark-ink-primary transition-colors shrink-0"
          @click="$emit('back')"
        >
          <ArrowLeft class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>学科笔记</span>
        </button>

        <span v-if="note.subject" class="text-ink-muted dark:text-dark-ink-muted truncate max-w-[180px]">
          / {{ stripLeadingEmoji(note.subject.name) }}
        </span>
        <span v-if="note.chapter" class="text-ink-muted dark:text-dark-ink-muted truncate max-w-[180px]">
          / {{ stripLeadingEmoji(note.chapter.name) }}
        </span>
      </div>

      <div class="flex flex-wrap items-center gap-1.5 shrink-0">
        <AppButton
          v-if="readonly && canFork"
          variant="primary"
          size="sm"
          :loading="forking"
          @click="$emit('fork')"
        >
          复刻到我的笔记
        </AppButton>

        <button
          v-if="!readonly"
          type="button"
          class="apple-btn-primary apple-btn-sm"
          @click="$emit('edit')"
        >
          <Pencil class="w-3.5 h-3.5 shrink-0" :stroke-width="1.75" aria-hidden="true" />
          <span>编辑</span>
        </button>

        <button
          type="button"
          class="apple-btn-secondary apple-btn-sm"
          @click="$emit('copy')"
        >
          <Check
            v-if="copied"
            class="w-3.5 h-3.5 text-status-mounted-text dark:text-dark-status-mounted-text shrink-0"
            :stroke-width="1.75"
            aria-hidden="true"
          />
          <Copy v-else class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>{{ copied ? '已复制' : '复制' }}</span>
        </button>

        <template v-if="!readonly && typeof note.id === 'number'">
          <a
            v-if="canAccessAdmin"
            :href="adminHref"
            target="_blank"
            rel="noopener noreferrer"
            class="apple-btn-secondary apple-btn-sm"
            title="自动登录并在后台中查看"
            @click.prevent="$emit('open-admin', note.id)"
          >
            <span>后台</span>
            <ExternalLink class="w-3 h-3 opacity-75 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          </a>

          <button
            type="button"
            class="h-[30px] w-[30px] rounded-lg inline-flex items-center justify-center text-ink-muted hover:text-danger-text hover:bg-danger-bg dark:text-dark-ink-muted dark:hover:text-dark-danger-text dark:hover:bg-dark-danger-bg transition-colors"
            title="删除笔记"
            aria-label="删除笔记"
            @click="$emit('delete')"
          >
            <Trash2 class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          </button>
        </template>
      </div>
    </header>

    <!-- 卡带只读快照提示条 -->
    <div
      v-if="readonly"
      class="px-4 py-2.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-strong dark:border-dark-border-strong flex flex-wrap items-center gap-2 text-xs text-ink-secondary dark:text-dark-ink-secondary"
    >
      <Layers class="w-4 h-4 shrink-0 text-accent dark:text-accent-dark" :stroke-width="1.5" aria-hidden="true" />
      <span>
        来自卡带「<strong class="font-medium text-ink-primary dark:text-dark-ink-primary">{{ stripLeadingEmoji(sourceTitle || '卡带') }}</strong>」<template v-if="sourceVersion"> v{{ sourceVersion }}</template> · 只读快照
      </span>
    </div>

    <!-- 居中阅读纸张 -->
    <article class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl px-6 py-7 sm:px-10 sm:py-9 space-y-6">
      <!-- 标题与元数据 -->
      <div class="space-y-3 pb-5 border-b border-border-subtle dark:border-dark-border-subtle">
        <div class="flex flex-wrap items-center gap-2 text-xs text-ink-muted dark:text-dark-ink-muted">
          <span
            class="px-2 py-0.5 rounded-md font-medium inline-flex items-center gap-1 border"
            :class="
              note.note_type === 'TIP'
                ? 'bg-status-draft-bg text-status-draft-text border-status-draft-border dark:bg-dark-status-draft-bg dark:text-dark-status-draft-text dark:border-dark-status-draft-border'
                : 'bg-surface-inset text-ink-secondary border-border-subtle dark:bg-dark-surface-inset dark:text-dark-ink-secondary dark:border-dark-border-subtle'
            "
          >
            <Lightbulb v-if="note.note_type === 'TIP'" class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
            <FileText v-else class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
            <span>{{ note.note_type === 'TIP' ? '快速 Tip' : '专题文章' }}</span>
          </span>

          <span class="font-mono tabular-nums">更新于 {{ note.updated_at || note.created_at }}</span>

          <span v-if="countSparkBindings(note) > 0" class="inline-flex items-center gap-1">
            <Pin class="w-3 h-3" :stroke-width="1.5" aria-hidden="true" />
            <span>{{ formatSparkBindingsSummary(note) }}</span>
          </span>
        </div>

        <h1 class="font-serif text-[26px] sm:text-[30px] font-medium tracking-[-0.02em] leading-[1.3] text-ink-primary dark:text-dark-ink-primary">
          {{ stripLeadingEmoji(note.title) }}
        </h1>
      </div>

      <!-- 正文阅读区 -->
      <div
        v-if="note.note_type === 'TIP'"
        class="p-5 sm:p-6 rounded-lg bg-status-draft-bg/60 dark:bg-dark-status-draft-bg border-l-2 border-accent dark:border-accent-dark space-y-2.5 min-w-0 overflow-x-auto"
      >
        <div class="text-xs font-medium text-status-draft-text dark:text-dark-status-draft-text flex items-center gap-1.5">
          <Lightbulb class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>核心备忘 / 避坑心法</span>
        </div>
        <FormulaRenderer
          v-if="note.content"
          :content="note.content"
          class="text-[15.5px] text-ink-primary dark:text-dark-ink-primary leading-[1.82]"
        />
      </div>

      <div
        v-else
        class="min-w-0 overflow-x-auto text-[15.5px] text-ink-primary dark:text-dark-ink-primary leading-[1.82] article-content"
      >
        <FormulaRenderer v-if="note.content" :content="note.content" />
      </div>

      <!-- 附件图（点击灯箱放大预览） -->
      <div v-if="note.image" class="space-y-2 pt-2">
        <h2 class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary flex items-center gap-1.5">
          <ImageIcon class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
          <span>笔记手绘图解 / 附件</span>
        </h2>
        <button
          type="button"
          class="w-full rounded-lg border border-border-subtle dark:border-dark-border-subtle overflow-hidden bg-surface-canvas dark:bg-dark-surface-canvas p-3 hover:border-border-strong dark:hover:border-dark-border-strong transition-colors cursor-zoom-in"
          title="点击放大查看图片"
          @click="$emit('preview-image', note.image, stripLeadingEmoji(note.title))"
        >
          <img :src="note.image" class="max-h-96 mx-auto object-contain rounded-md" alt="笔记附件图" />
        </button>
      </div>

      <!-- 关联考点 / 错题 / 试卷题目 -->
      <SparkBindingsDisplay
        v-if="!readonly || (note.knowledge_points?.length || 0) > 0"
        :knowledge-points="note.knowledge_points || []"
        :mistakes="note.related_mistakes || []"
        :questions="note.related_questions || []"
        :readonly="readonly"
        @edit="$emit('edit')"
      />
    </article>
  </div>
</template>

<script setup lang="ts">
import {
  ArrowLeft,
  Check,
  Copy,
  ExternalLink,
  FileText,
  Image as ImageIcon,
  Layers,
  Lightbulb,
  Pencil,
  Pin,
  Trash2,
} from 'lucide-vue-next'
import type { SubjectSpark } from '@/types'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import { countSparkBindings, formatSparkBindingsSummary } from '@/utils/sparkBindings'
import AppButton from '@/components/common/AppButton.vue'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import SparkBindingsDisplay from '@/components/sparks/SparkBindingsDisplay.vue'

defineProps<{
  note: SubjectSpark
  readonly: boolean
  canFork: boolean
  forking: boolean
  copied: boolean
  canAccessAdmin: boolean
  adminHref: string
  sourceTitle?: string
  sourceVersion?: string
}>()

defineEmits<{
  back: []
  edit: []
  copy: []
  delete: []
  fork: []
  'open-admin': [noteId: number]
  'preview-image': [url: string, title?: string]
}>()
</script>

<style scoped>
.article-content :deep(h1),
.article-content :deep(h2),
.article-content :deep(h3) {
  font-weight: 600;
  margin-top: 1.4em;
  margin-bottom: 0.55em;
  color: var(--ink-primary);
  letter-spacing: -0.015em;
}
.article-content :deep(p) {
  margin-bottom: 0.9em;
  line-height: 1.82;
}
.article-content :deep(blockquote) {
  border-left: 2px solid var(--accent);
  padding-left: 1rem;
  margin: 0.9em 0;
  color: var(--ink-secondary);
}
.article-content :deep(ul),
.article-content :deep(ol) {
  margin-left: 1.25em;
  margin-bottom: 0.9em;
}
.article-content :deep(li) {
  margin-bottom: 0.25em;
}
.article-content :deep(.katex-display-wrapper),
.article-content :deep(table) {
  max-width: 100%;
  overflow-x: auto;
}
</style>
