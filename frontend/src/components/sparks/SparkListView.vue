<template>
  <div class="max-w-[880px] mx-auto space-y-5 pb-12">
    <!-- 顶部衬线页头与唯一实心主按钮 -->
    <PageHeader title="学科笔记">
      <template #subtitle>
        <span class="font-mono tabular-nums">
          共 {{ filteredNotes.length }} 篇<template v-if="hasActiveFilter"> · 已从 {{ totalNotes }} 篇中筛选</template>
        </span>
      </template>
      <template #actions>
        <button
          type="button"
          class="apple-btn-primary shrink-0"
          @click="$emit('create')"
        >
          <Plus class="w-4 h-4" :stroke-width="1.75" aria-hidden="true" />
          <span>记笔记</span>
        </button>
      </template>
    </PageHeader>

    <!-- 独立全宽搜索框（对齐 Claude 列表页） -->
    <div class="relative w-full">
      <label for="spark-list-search" class="sr-only">搜索学科笔记</label>
      <Search
        class="w-4 h-4 text-ink-muted dark:text-dark-ink-muted absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
        :stroke-width="1.5"
        aria-hidden="true"
      />
      <input
        id="spark-list-search"
        :value="search"
        type="search"
        placeholder="搜索笔记标题、正文或公式..."
        class="apple-input apple-input-search w-full h-10 text-sm rounded-lg"
        @input="$emit('update:search', ($event.target as HTMLInputElement).value)"
      />
      <button
        v-if="search"
        type="button"
        class="absolute right-2.5 top-1/2 -translate-y-1/2 text-ink-muted hover:text-ink-primary dark:text-dark-ink-muted dark:hover:text-dark-ink-primary p-1 rounded"
        title="清空搜索"
        aria-label="清空搜索"
        @click="$emit('clear-search')"
      >
        <X class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
      </button>
    </div>

    <!-- 筛选条与列表 Seamless 衔接 -->
    <div>
      <!-- 单行精简筛选条：左侧学科/卡带下划线 Tab + 右侧克制中性形式切换 -->
      <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-3 border-b border-border-subtle dark:border-dark-border-subtle">
        <div
          class="flex items-center gap-5 overflow-x-auto no-scrollbar max-w-full min-w-0"
          role="tablist"
          aria-label="学科与卡带筛选"
        >
          <button
            type="button"
            role="tab"
            :aria-selected="selectedFilterKey === ''"
            class="shrink-0 whitespace-nowrap text-sm pb-2.5 -mb-px border-b-2 transition-colors"
            :class="
              selectedFilterKey === ''
                ? 'border-ink-primary dark:border-dark-ink-primary text-ink-primary dark:text-dark-ink-primary font-medium'
                : 'border-transparent text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary'
            "
            @click="$emit('select-filter', '')"
          >
            全部学科
          </button>

          <button
            v-for="tab in filterTabs"
            :key="tab.key"
            type="button"
            role="tab"
            :aria-selected="selectedFilterKey === tab.key"
            class="shrink-0 whitespace-nowrap text-sm pb-2.5 -mb-px border-b-2 transition-colors inline-flex items-center gap-1.5"
            :class="
              selectedFilterKey === tab.key
                ? 'border-ink-primary dark:border-dark-ink-primary text-ink-primary dark:text-dark-ink-primary font-medium'
                : 'border-transparent text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary'
            "
            @click="$emit('select-filter', tab.key)"
          >
            <Layers v-if="tab.isCartridge" class="w-3.5 h-3.5 shrink-0 opacity-75" :stroke-width="1.5" aria-hidden="true" />
            <span>{{ stripLeadingEmoji(tab.name) }}</span>
          </button>
        </div>

        <div
          class="apple-segmented-container apple-segmented-sm shrink-0 self-start sm:self-auto mb-2"
          role="tablist"
          aria-label="笔记形式筛选"
        >
          <button
            type="button"
            role="tab"
            :aria-selected="noteType === ''"
            class="apple-segmented-btn"
            :class="noteType === '' ? 'apple-segmented-btn-active' : ''"
            @click="$emit('select-type', '')"
          >
            不限
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="noteType === 'ARTICLE'"
            class="apple-segmented-btn"
            :class="noteType === 'ARTICLE' ? 'apple-segmented-btn-active' : ''"
            @click="$emit('select-type', 'ARTICLE')"
          >
            文章
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="noteType === 'TIP'"
            class="apple-segmented-btn"
            :class="noteType === 'TIP' ? 'apple-segmented-btn-active' : ''"
            @click="$emit('select-type', 'TIP')"
          >
            Tip
          </button>
        </div>
      </div>

      <!-- 加载骨架：紧接筛选条底边线 -->
      <div
        v-if="loading"
        class="divide-y divide-border-subtle dark:divide-dark-border-subtle border-b border-border-subtle dark:border-dark-border-subtle"
        aria-busy="true"
      >
        <div v-for="i in 5" :key="i" class="py-4 px-2 space-y-2 animate-pulse">
          <div class="h-4 w-2/3 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
          <div class="h-3.5 w-full max-w-xl rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
          <div class="h-3 w-40 rounded bg-surface-inset dark:bg-dark-surface-inset"></div>
        </div>
      </div>

      <!-- 空态 A：库内 0 篇笔记 -->
      <div
        v-else-if="totalNotes === 0"
        class="mt-5 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle px-6 py-16 text-center space-y-3"
      >
        <div class="w-11 h-11 mx-auto rounded-xl bg-surface-inset dark:bg-dark-surface-inset flex items-center justify-center text-ink-muted dark:text-dark-ink-muted">
          <BookOpen class="w-5 h-5" :stroke-width="1.5" aria-hidden="true" />
        </div>
        <h2 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
          还没有学科笔记
        </h2>
        <p class="text-sm text-ink-secondary dark:text-dark-ink-secondary">
          可新建个人总结与解题心法，或从卡带中心挂载精选专题笔记。
        </p>
        <div class="flex items-center justify-center gap-2.5 pt-2">
          <AppButton variant="secondary" size="sm" @click="$emit('go-cartridges')">
            <Layers class="w-3.5 h-3.5" :stroke-width="1.5" aria-hidden="true" />
            <span>去卡带中心</span>
          </AppButton>
          <AppButton variant="primary" size="sm" @click="$emit('create')">
            <Plus class="w-3.5 h-3.5" :stroke-width="1.75" aria-hidden="true" />
            <span>记笔记</span>
          </AppButton>
        </div>
      </div>

      <!-- 空态 B：筛选/搜索无结果 -->
      <div
        v-else-if="filteredNotes.length === 0"
        class="mt-5 rounded-xl bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle px-6 py-14 text-center space-y-3"
      >
        <h2 class="font-serif text-lg font-medium text-ink-primary dark:text-dark-ink-primary">
          未找到符合条件的笔记
        </h2>
        <p class="text-xs text-ink-secondary dark:text-dark-ink-secondary">
          换个关键词，或清空当前筛选条件查看全部笔记。
        </p>
        <div class="pt-1">
          <button type="button" class="apple-btn-secondary apple-btn-sm" @click="$emit('reset-filters')">
            清空筛选
          </button>
        </div>
      </div>

      <!-- 暖纸画布细分割线列表（无嵌套卡片，无嵌套 button） -->
      <ul
        v-else
        role="list"
        aria-label="学科笔记列表"
        class="divide-y divide-border-subtle dark:divide-dark-border-subtle border-b border-border-subtle dark:border-dark-border-subtle"
      >
        <li
          v-for="note in filteredNotes"
          :key="String(note.id)"
          class="group flex items-center gap-3 px-2 transition-colors hover:bg-surface-inset/45 dark:hover:bg-dark-surface-inset/40"
        >
          <button
            type="button"
            class="min-w-0 flex-1 py-4 px-2 text-left space-y-1.5 rounded-lg"
            @click="$emit('select-note', note)"
          >
            <!-- 标题行 -->
            <div class="flex items-center gap-2 min-w-0">
              <Lightbulb
                v-if="note.note_type === 'TIP'"
                class="w-4 h-4 shrink-0 text-status-draft-text dark:text-dark-status-draft-text"
                :stroke-width="1.5"
                aria-hidden="true"
              />
              <FileText
                v-else
                class="w-4 h-4 shrink-0 text-ink-muted dark:text-dark-ink-muted"
                :stroke-width="1.5"
                aria-hidden="true"
              />
              <span class="text-[15px] font-medium text-ink-primary dark:text-dark-ink-primary line-clamp-1 leading-snug">
                {{ stripLeadingEmoji(note.title) }}
              </span>
            </div>

            <!-- 1 行清洗后的正文摘要 -->
            <p
              v-if="getExcerpt(note.content)"
              class="pl-6 text-xs text-ink-secondary dark:text-dark-ink-secondary line-clamp-1 leading-relaxed"
            >
              {{ getExcerpt(note.content) }}
            </p>

            <!-- 低噪元信息行（最多 3 项 + 等宽日期） -->
            <div class="pl-6 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs text-ink-muted dark:text-dark-ink-muted">
              <span v-if="isReadonly(note)" class="inline-flex items-center gap-1 truncate max-w-[180px]">
                <Layers class="w-3 h-3 shrink-0" :stroke-width="1.5" aria-hidden="true" />
                <span class="truncate">{{ stripLeadingEmoji(getSourceLabel(note)) }}</span>
              </span>
              <span v-else-if="note.subject" class="truncate max-w-[160px]">
                {{ stripLeadingEmoji(note.subject.name) }}
              </span>

              <span
                v-if="note.note_type === 'TIP'"
                class="px-1.5 py-0.5 rounded bg-status-draft-bg text-status-draft-text dark:bg-dark-status-draft-bg dark:text-dark-status-draft-text text-[11px] font-medium leading-none"
              >
                Tip
              </span>

              <span
                v-if="countSparkBindings(note) > 0"
                class="inline-flex items-center gap-0.5 font-mono tabular-nums shrink-0"
                :title="formatSparkBindingsSummary(note)"
              >
                <Pin class="w-3 h-3" :stroke-width="1.5" aria-hidden="true" />
                <span>{{ countSparkBindings(note) }}</span>
              </span>

              <span class="font-mono tabular-nums shrink-0">
                {{ formatSparkListDate(note.updated_at || note.created_at) }}
              </span>
            </div>
          </button>

          <!-- 右侧独立缩略图与幽灵编辑入口 -->
          <div class="flex items-center gap-2 pr-2 shrink-0">
            <img
              v-if="note.image"
              :src="note.image"
              alt="笔记附图"
              class="w-11 h-11 rounded-md object-cover border border-border-subtle dark:border-dark-border-subtle bg-surface-card dark:bg-dark-surface-card shrink-0"
            />

            <button
              v-if="!isReadonly(note) && typeof note.id === 'number'"
              type="button"
              class="inline-flex items-center gap-1 h-7 px-2.5 rounded-md text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-card dark:hover:bg-dark-surface-card border border-transparent hover:border-border-subtle dark:hover:border-dark-border-subtle transition-all md:opacity-0 md:group-hover:opacity-100 md:group-focus-within:opacity-100 focus-visible:opacity-100 whitespace-nowrap"
              :aria-label="`编辑笔记：${stripLeadingEmoji(note.title)}`"
              @click="$emit('edit-note', note)"
            >
              <Pencil class="w-3.5 h-3.5 shrink-0" :stroke-width="1.5" aria-hidden="true" />
              <span>编辑</span>
            </button>

            <ChevronRight
              class="w-4 h-4 text-ink-muted/70 dark:text-dark-ink-muted/70 group-hover:text-ink-secondary dark:group-hover:text-dark-ink-secondary transition-colors shrink-0 pointer-events-none"
              :stroke-width="1.5"
              aria-hidden="true"
            />
          </div>
        </li>
      </ul>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import {
  BookOpen,
  ChevronRight,
  FileText,
  Layers,
  Lightbulb,
  Pencil,
  Pin,
  Plus,
  Search,
  X,
} from 'lucide-vue-next'
import type { SubjectSpark } from '@/types'
import { stripLeadingEmoji } from '@/utils/choiceCheck'
import { countSparkBindings, formatSparkBindingsSummary } from '@/utils/sparkBindings'
import { extractSparkExcerpt, formatSparkListDate } from '@/utils/sparkExcerpt'
import PageHeader from '@/components/common/PageHeader.vue'
import AppButton from '@/components/common/AppButton.vue'

export interface SparkFilterTab {
  key: string
  name: string
  count: number
  isCartridge: boolean
}

const props = defineProps<{
  loading: boolean
  totalNotes: number
  filteredNotes: SubjectSpark[]
  filteredNotesTotal: number
  articleCount: number
  tipCount: number
  filterTabs: SparkFilterTab[]
  selectedFilterKey: string
  noteType: string
  search: string
  isReadonly: (note: SubjectSpark) => boolean
  getSourceLabel: (note: SubjectSpark) => string
}>()

defineEmits<{
  'update:search': [value: string]
  'clear-search': []
  'select-filter': [key: string]
  'select-type': [type: string]
  'reset-filters': []
  'select-note': [note: SubjectSpark]
  'edit-note': [note: SubjectSpark]
  'create': []
  'go-cartridges': []
}>()

const hasActiveFilter = computed(() =>
  Boolean(props.selectedFilterKey || props.noteType || props.search.trim()),
)

function getExcerpt(content?: string): string {
  return extractSparkExcerpt(content, 110)
}
</script>
