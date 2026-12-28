<template>
  <div class="max-w-[820px] mx-auto space-y-5 pb-14">
    <!-- 顶部无干扰操作栏 -->
    <header class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center gap-2.5 min-w-0">
        <button
          type="button"
          class="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border border-border-strong dark:border-dark-border-strong bg-surface-card dark:bg-dark-surface-card hover:bg-surface-inset dark:hover:bg-dark-surface-inset text-xs font-medium text-ink-primary dark:text-dark-ink-primary transition-colors shrink-0"
          @click="$emit('cancel')"
        >
          <ArrowLeft class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <span>{{ form.id ? '返回文章' : '学科笔记' }}</span>
        </button>

        <span class="text-xs text-ink-muted dark:text-dark-ink-muted">
          {{ form.id ? '编辑中' : '新建笔记' }}
        </span>
      </div>

      <div class="flex flex-wrap items-center gap-2 shrink-0">
        <div class="apple-segmented-container apple-segmented-sm">
          <button
            type="button"
            class="apple-segmented-btn"
            :class="mode === 'write' ? 'apple-segmented-btn-active' : ''"
            @click="mode = 'write'"
          >
            写作
          </button>
          <button
            type="button"
            class="apple-segmented-btn"
            :class="mode === 'preview' ? 'apple-segmented-btn-active' : ''"
            @click="mode = 'preview'"
          >
            预览
          </button>
        </div>

        <button
          type="button"
          class="apple-btn-secondary apple-btn-sm"
          @click="$emit('cancel')"
        >
          取消
        </button>

        <button
          type="submit"
          form="spark-article-editor-form"
          :disabled="saving"
          class="apple-btn-primary apple-btn-sm"
        >
          {{ saving ? '保存中...' : '保存笔记' }}
        </button>
      </div>
    </header>

    <!-- 文档编辑纸张 -->
    <form
      id="spark-article-editor-form"
      class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl px-6 py-7 sm:px-10 sm:py-9 space-y-6"
      @submit.prevent="$emit('save')"
    >
      <!-- 顶部单行元信息：所属学科 + 形式 + 快捷键提示 -->
      <div class="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-border-subtle dark:border-dark-border-subtle">
        <div class="flex flex-wrap items-center gap-2.5">
          <label for="spark-subject-select" class="sr-only">所属学科</label>
          <select
            id="spark-subject-select"
            v-model="form.subject_id"
            class="apple-select w-auto min-w-[120px] max-w-[240px] h-8 text-xs pr-8"
          >
            <option v-for="s in privateSubjects" :key="s.id" :value="s.id">
              {{ stripLeadingEmoji(s.name) }}
            </option>
          </select>

          <div class="inline-flex items-center gap-1 p-0.5 rounded-lg bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle h-8">
            <button
              type="button"
              class="h-full px-2.5 rounded-md text-xs font-medium inline-flex items-center gap-1 transition-colors border"
              :class="
                form.note_type === 'ARTICLE'
                  ? 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-strong text-ink-primary dark:text-dark-ink-primary'
                  : 'border-transparent text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary'
              "
              @click="form.note_type = 'ARTICLE'"
            >
              <FileText class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
              <span>文章</span>
            </button>
            <button
              type="button"
              class="h-full px-2.5 rounded-md text-xs font-medium inline-flex items-center gap-1 transition-colors border"
              :class="
                form.note_type === 'TIP'
                  ? 'bg-surface-card dark:bg-dark-surface-card border-border-subtle dark:border-dark-border-strong text-status-draft-text dark:text-dark-status-draft-text'
                  : 'border-transparent text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary'
              "
              @click="form.note_type = 'TIP'"
            >
              <Lightbulb class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
              <span>Tip</span>
            </button>
          </div>
        </div>

        <span class="hidden sm:inline text-xs text-ink-muted dark:text-dark-ink-muted font-mono">
          Ctrl/⌘ + S 保存
        </span>
      </div>

      <!-- 写作模式 -->
      <template v-if="mode === 'write'">
        <div>
          <label for="spark-title-input" class="sr-only">笔记标题</label>
          <input
            id="spark-title-input"
            v-model="form.title"
            type="text"
            placeholder="输入笔记标题..."
            class="w-full bg-transparent border-0 p-0 font-serif text-[26px] sm:text-[30px] font-medium tracking-[-0.02em] leading-[1.3] text-ink-primary dark:text-dark-ink-primary placeholder:text-ink-muted/65 dark:placeholder:text-dark-ink-muted/65 focus:outline-none focus:ring-0"
            @keydown.enter="handleTitleEnter"
          />
        </div>

        <div class="space-y-2">
          <label for="spark-content-input" class="sr-only">笔记正文</label>
          <textarea
            id="spark-content-input"
            ref="contentTextareaRef"
            v-model="form.content"
            rows="16"
            placeholder="开始撰写做题笔记、避坑心法或定理推导..."
            class="editor-textarea w-full bg-transparent border-0 p-0 text-[15px] font-mono text-ink-primary dark:text-dark-ink-primary placeholder:text-ink-muted/65 dark:placeholder:text-dark-ink-muted/65 focus:outline-none focus:ring-0 leading-[1.78] resize-y"
          ></textarea>
          <p class="pt-2 border-t border-border-subtle dark:border-dark-border-subtle text-xs text-ink-muted dark:text-dark-ink-muted">
            支持 Markdown 与 LaTeX 公式，行内 <code class="font-mono bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary px-1 py-0.5 rounded">$...$</code>，独立公式块 <code class="font-mono bg-surface-inset dark:bg-dark-surface-inset text-ink-primary dark:text-dark-ink-primary px-1 py-0.5 rounded">$$...$$</code>。
          </p>
        </div>
      </template>

      <!-- 预览模式 -->
      <div v-else class="space-y-5 min-h-[420px]">
        <h1 class="font-serif text-[26px] sm:text-[30px] font-medium tracking-[-0.02em] leading-[1.3] text-ink-primary dark:text-dark-ink-primary">
          {{ form.title.trim() || '未命名笔记' }}
        </h1>

        <div
          v-if="form.note_type === 'TIP'"
          class="p-5 sm:p-6 rounded-lg bg-status-draft-bg/60 dark:bg-dark-status-draft-bg border-l-2 border-accent dark:border-accent-dark space-y-2.5 min-w-0 overflow-x-auto"
        >
          <div class="text-xs font-medium text-status-draft-text dark:text-dark-status-draft-text flex items-center gap-1.5">
            <Lightbulb class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
            <span>核心备忘 / 避坑心法</span>
          </div>
          <FormulaRenderer
            v-if="form.content.trim()"
            :content="form.content"
            class="text-[15.5px] text-ink-primary dark:text-dark-ink-primary leading-[1.82]"
          />
          <p v-else class="text-sm text-ink-muted dark:text-dark-ink-muted">暂无正文内容</p>
        </div>

        <div
          v-else
          class="min-w-0 overflow-x-auto text-[15.5px] text-ink-primary dark:text-dark-ink-primary leading-[1.82] article-preview"
        >
          <FormulaRenderer v-if="form.content.trim()" :content="form.content" />
          <p v-else class="text-sm text-ink-muted dark:text-dark-ink-muted">暂无正文内容</p>
        </div>
      </div>

      <!-- 折叠式关联绑定区（置于正文下方，不挤占顶部写作空间） -->
      <div class="pt-4 border-t border-border-subtle dark:border-dark-border-subtle space-y-3">
        <button
          type="button"
          class="inline-flex items-center gap-2 text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors"
          :aria-expanded="bindingsExpanded"
          @click="bindingsExpanded = !bindingsExpanded"
        >
          <ChevronDown
            class="w-3.5 h-3.5 transition-transform"
            :class="bindingsExpanded ? 'rotate-0' : '-rotate-90'"
            :stroke-width="1.5"
            aria-hidden="true"
          />
          <Link2 class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
          <span>关联知识与例题</span>
          <span
            v-if="bindingCount > 0"
            class="px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset font-mono tabular-nums text-[11px] text-ink-primary dark:text-dark-ink-primary"
          >
            {{ bindingCount }}
          </span>
        </button>

        <SparkBindingsEditor
          v-if="bindingsExpanded"
          :knowledge-points="form.knowledge_points"
          :mistakes="mistakes"
          :questions="form.related_questions"
          :mistake-ids-str="form.mistake_ids_str"
          @update:mistake-ids-str="$emit('update:mistakeIdsStr', $event)"
          @open-picker="$emit('open-picker', $event)"
          @remove-kp="$emit('remove-kp', $event)"
          @remove-mistake="$emit('remove-mistake', $event)"
          @remove-question="$emit('remove-question', $event)"
        />
      </div>
    </form>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowLeft, ChevronDown, FileText, Lightbulb, Link2 } from 'lucide-vue-next'
import type {
  NoteRelatedKnowledgePoint,
  NoteRelatedMistake,
  NoteRelatedQuestion,
} from '@/types'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import SparkBindingsEditor from '@/components/sparks/SparkBindingsEditor.vue'

export interface SparkEditorForm {
  id: number | undefined
  title: string
  note_type: 'ARTICLE' | 'TIP'
  subject_id: number | undefined
  content: string
  mistake_ids_str: string
  knowledge_points: NoteRelatedKnowledgePoint[]
  related_questions: NoteRelatedQuestion[]
}

const props = defineProps<{
  form: SparkEditorForm
  privateSubjects: Array<{ id: number; name: string }>
  mistakes: NoteRelatedMistake[]
  saving: boolean
}>()

const emit = defineEmits<{
  cancel: []
  save: []
  'update:mistakeIdsStr': [value: string]
  'open-picker': [mode: 'kp' | 'mistake' | 'question']
  'remove-kp': [id: number | string]
  'remove-mistake': [id: number]
  'remove-question': [id: number | string]
}>()

const mode = ref<'write' | 'preview'>('write')
const contentTextareaRef = ref<HTMLTextAreaElement | null>(null)

const bindingCount = computed(() =>
  props.form.knowledge_points.length +
  props.mistakes.length +
  props.form.related_questions.length,
)

// 已有绑定时默认展开，空白时默认折叠以留出最大写作视野
const bindingsExpanded = ref(bindingCount.value > 0)

function handleTitleEnter(event: KeyboardEvent) {
  event.preventDefault()
  // 中文输入法选词确认期间不跳转焦点
  if (event.isComposing || event.keyCode === 229) {
    return
  }
  contentTextareaRef.value?.focus()
}

function handleKeydown(event: KeyboardEvent) {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 's') {
    event.preventDefault()
    if (!props.saving) {
      emit('save')
    }
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
})
</script>

<style scoped>
.editor-textarea {
  width: 100%;
  height: auto;
  min-block-size: 360px;
  field-sizing: content;
}

.article-preview :deep(h1),
.article-preview :deep(h2),
.article-preview :deep(h3) {
  font-weight: 600;
  margin-top: 1.4em;
  margin-bottom: 0.55em;
  color: var(--ink-primary);
  letter-spacing: -0.015em;
}
.article-preview :deep(p) {
  margin-bottom: 0.9em;
  line-height: 1.82;
}
.article-preview :deep(blockquote) {
  border-left: 2px solid var(--accent);
  padding-left: 1rem;
  margin: 0.9em 0;
  color: var(--ink-secondary);
}
.article-preview :deep(ul),
.article-preview :deep(ol) {
  margin-left: 1.25em;
  margin-bottom: 0.9em;
}
.article-preview :deep(li) {
  margin-bottom: 0.25em;
}
.article-preview :deep(.katex-display-wrapper),
.article-preview :deep(table) {
  max-width: 100%;
  overflow-x: auto;
}
</style>
