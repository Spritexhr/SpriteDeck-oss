<template>
  <section
    aria-label="近期学习记录"
    class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl overflow-hidden"
  >
    <!-- 顶部栏：双 Tab 分段切换 + 查看全部 -->
    <div class="px-5 py-3.5 border-b border-border-subtle dark:border-dark-border-subtle flex flex-wrap items-center justify-between gap-3">
      <div
        role="tablist"
        aria-label="近期记录分类"
        class="apple-segmented-container"
      >
        <button
          id="dashboard-tab-mistakes"
          type="button"
          role="tab"
          :aria-selected="activeTab === 'mistakes'"
          aria-controls="dashboard-panel-mistakes"
          @click="activeTab = 'mistakes'"
          class="apple-segmented-btn"
          :class="activeTab === 'mistakes' ? 'apple-segmented-btn-active' : ''"
        >
          <span>待复盘错题</span>
          <span class="apple-segmented-badge">{{ dueTotal }}</span>
        </button>

        <button
          id="dashboard-tab-notes"
          type="button"
          role="tab"
          :aria-selected="activeTab === 'notes'"
          aria-controls="dashboard-panel-notes"
          @click="activeTab = 'notes'"
          class="apple-segmented-btn"
          :class="activeTab === 'notes' ? 'apple-segmented-btn-active' : ''"
        >
          <span>近期笔记</span>
          <span class="apple-segmented-badge">{{ notesTotal }}</span>
        </button>
      </div>

      <router-link
        :to="viewAllTarget.to"
        class="inline-flex items-center gap-1 text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors shrink-0"
      >
        <span>查看全部</span>
        <ArrowRight class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
      </router-link>
    </div>

    <!-- 加载骨架 -->
    <div v-if="loading" class="divide-y divide-border-subtle dark:divide-dark-border-subtle" aria-busy="true">
      <div v-for="i in 3" :key="i" class="px-5 py-3.5 flex items-center justify-between gap-4 animate-pulse">
        <div class="h-4 flex-1 max-w-md rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
        <div class="h-5 w-24 rounded bg-surface-inset dark:bg-dark-surface-inset shrink-0"></div>
      </div>
    </div>

    <!-- 错题列表面板 -->
    <div
      v-else-if="activeTab === 'mistakes'"
      id="dashboard-panel-mistakes"
      role="tabpanel"
      aria-labelledby="dashboard-tab-mistakes"
    >
      <ul v-if="mistakeRows.length > 0" class="divide-y divide-border-subtle dark:divide-dark-border-subtle">
        <li v-for="row in mistakeRows" :key="row.key">
          <router-link
            :to="row.to"
            class="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 sm:gap-4 hover:bg-surface-inset/70 dark:hover:bg-dark-surface-inset/70 transition-colors group"
          >
            <div class="min-w-0 flex-1 overflow-x-auto pr-1">
              <FormulaRenderer
                :content="row.preview"
                class="dashboard-formula-preview text-sm text-ink-primary dark:text-dark-ink-primary"
              />
            </div>

            <!-- 严格限制 2-3 个轻量元信息：学科/来源、错因标签、星标 -->
            <div class="flex items-center gap-2 shrink-0 text-xs">
              <span class="text-ink-secondary dark:text-dark-ink-secondary max-w-[140px] truncate">
                {{ row.subjectLabel }}
              </span>
              <span
                v-if="row.reasonLabel"
                class="px-2 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary whitespace-nowrap"
              >
                {{ row.reasonLabel }}
              </span>
              <Star
                v-if="row.isStarred"
                class="w-3.5 h-3.5 text-status-draft-text dark:text-dark-status-draft-text fill-current shrink-0"
                :stroke-width="1.5"
                aria-label="重点星标"
              />
            </div>
          </router-link>
        </li>
      </ul>

      <div v-else class="px-5 py-10 text-center space-y-3">
        <p class="text-sm text-ink-secondary dark:text-dark-ink-secondary">
          当前暂无待复盘错题，去试卷库继续练习。
        </p>
        <router-link
          to="/questions"
          class="inline-flex items-center gap-1.5 h-8 px-3 rounded-md border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
        >
          <span>浏览试卷库</span>
        </router-link>
      </div>
    </div>

    <!-- 近期笔记列表面板 -->
    <div
      v-else
      id="dashboard-panel-notes"
      role="tabpanel"
      aria-labelledby="dashboard-tab-notes"
    >
      <ul v-if="noteRows.length > 0" class="divide-y divide-border-subtle dark:divide-dark-border-subtle">
        <li v-for="row in noteRows" :key="row.key">
          <router-link
            :to="row.to"
            class="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 sm:gap-4 hover:bg-surface-inset/70 dark:hover:bg-dark-surface-inset/70 transition-colors"
          >
            <div class="min-w-0 flex-1 overflow-x-auto pr-1">
              <FormulaRenderer
                :content="row.title"
                class="dashboard-formula-preview text-sm font-medium text-ink-primary dark:text-dark-ink-primary"
              />
            </div>

            <!-- 严格限制 3 个轻量元信息：学科、类型、短日期 -->
            <div class="flex items-center gap-2 shrink-0 text-xs">
              <span class="text-ink-secondary dark:text-dark-ink-secondary max-w-[140px] truncate">
                {{ row.subjectLabel }}
              </span>
              <span
                v-if="row.typeLabel"
                class="px-2 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset border border-border-subtle dark:border-dark-border-subtle text-ink-secondary dark:text-dark-ink-secondary whitespace-nowrap"
              >
                {{ row.typeLabel }}
              </span>
              <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted whitespace-nowrap">
                {{ row.shortDate }}
              </span>
            </div>
          </router-link>
        </li>
      </ul>

      <div v-else class="px-5 py-10 text-center space-y-3">
        <p class="text-sm text-ink-secondary dark:text-dark-ink-secondary">
          暂无近期学科笔记，前往笔记库记录。
        </p>
        <router-link
          to="/sparks"
          class="inline-flex items-center gap-1.5 h-8 px-3 rounded-md border border-border-strong dark:border-dark-border-strong text-xs font-medium text-ink-primary dark:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
        >
          <span>前往笔记库</span>
        </router-link>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, Star } from 'lucide-vue-next'
import FormulaRenderer from '@/components/common/FormulaRenderer.vue'
import type { MistakeRecord, SubjectSpark } from '@/types'
import { buildMistakeRowMeta, buildNoteRowMeta } from '@/utils/dashboardDisplay'

const props = defineProps<{
  mistakes: MistakeRecord[]
  notes: SubjectSpark[]
  dueTotal: number
  notesTotal: number
  loading?: boolean
}>()

const activeTab = ref<'mistakes' | 'notes'>('mistakes')

const mistakeRows = computed(() =>
  props.mistakes.slice(0, 5).map(item => ({
    key: `mistake-${item.id}`,
    ...buildMistakeRowMeta(item),
  }))
)

const noteRows = computed(() =>
  props.notes.slice(0, 5).map(item => ({
    key: `note-${item.id}`,
    ...buildNoteRowMeta(item),
  }))
)

const viewAllTarget = computed(() =>
  activeTab.value === 'mistakes' ? { to: '/mistakes' } : { to: '/sparks' }
)
</script>

<style scoped>
.dashboard-formula-preview {
  line-height: 1.5;
  max-width: 100%;
}

.dashboard-formula-preview :deep(p) {
  margin-bottom: 0;
}

.dashboard-formula-preview :deep(.katex-display-wrapper) {
  margin: 0.25rem 0;
  overflow-x: auto;
  max-width: 100%;
}

.dashboard-formula-preview :deep(.katex-display) {
  margin: 0.15rem 0 !important;
  text-align: left;
  overflow-x: auto;
  overflow-y: hidden;
}

.dashboard-formula-preview :deep(img) {
  max-height: 1.5rem;
  display: inline-block;
  border-radius: 0.25rem;
}
</style>
