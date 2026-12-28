<template>
  <button
    type="button"
    :aria-pressed="selected"
    @click="$emit('select')"
    class="group h-full w-full text-left p-4 rounded-xl bg-surface-card dark:bg-dark-surface-card border flex flex-col justify-between gap-4 transition-colors cursor-pointer"
    :class="
      selected
        ? 'border-accent dark:border-accent-dark ring-1 ring-accent/20 dark:ring-accent-dark/30'
        : 'border-border-subtle dark:border-dark-border-subtle hover:border-border-strong dark:hover:border-dark-border-strong'
    "
  >
    <!-- 槽位 1 + 2：学科线性图标、标题、单状态徽章；槽位 3：单行无 0 值摘要 -->
    <div class="flex items-start justify-between gap-3 w-full min-w-0">
      <div class="flex items-start gap-3 min-w-0 flex-1">
        <div
          class="w-9 h-9 rounded-lg flex items-center justify-center shrink-0 border border-border-subtle dark:border-dark-border-subtle"
          :class="iconTileClass"
          aria-hidden="true"
        >
          <component :is="subjectIconComponent" class="w-[18px] h-[18px]" :stroke-width="1.5" />
        </div>

        <div class="min-w-0 flex-1">
          <div class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary leading-snug line-clamp-2">
            {{ title }}
          </div>
          <div class="text-xs font-mono tabular-nums text-ink-secondary dark:text-dark-ink-secondary mt-1 truncate">
            {{ summaryLine }}
          </div>
        </div>
      </div>

      <span
        v-if="badgeText"
        class="shrink-0 inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border whitespace-nowrap"
        :class="badgeClass"
      >
        {{ badgeText }}
      </span>
    </div>

    <!-- 槽位 4：底部版本/作者信息 + 极简状态点与选中标识 -->
    <div class="w-full pt-3 border-t border-border-subtle dark:border-dark-border-subtle flex items-center justify-between gap-2 text-xs">
      <div class="flex items-center gap-1.5 min-w-0 truncate">
        <span
          v-if="hasPendingChanges"
          class="w-2 h-2 rounded-full bg-status-draft-text dark:bg-dark-status-draft-text shrink-0"
          aria-hidden="true"
        ></span>
        <span
          class="truncate"
          :class="
            hasPendingChanges
              ? 'text-status-draft-text dark:text-dark-status-draft-text font-medium font-mono tabular-nums'
              : 'text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums'
          "
        >
          {{ metaText }}
        </span>
      </div>

      <div class="flex items-center gap-1.5 shrink-0">
        <span class="w-2 h-2 rounded-full shrink-0" :class="dotClass" aria-hidden="true"></span>
        <span
          v-if="selected"
          class="text-xs font-medium text-accent dark:text-accent-dark whitespace-nowrap"
        >
          当前选中
        </span>
      </div>
    </div>
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import {
  BookOpen,
  Cpu,
  FlaskConical,
  Landmark,
  Layers,
  Sigma,
} from 'lucide-vue-next'
import type { CartridgeStats } from '@/types'
import {
  formatCartridgeCompactStats,
  resolveSubjectIconKind,
} from '@/utils/cartridgeDisplay'

export type CartridgeBadgeTone = 'mounted' | 'draft' | 'unmounted'

const props = defineProps<{
  title: string
  subjectTag?: string
  subjectName?: string
  stats?: CartridgeStats
  badgeText?: string
  badgeTone?: CartridgeBadgeTone
  summaryOverride?: string
  metaText?: string
  dotTone?: CartridgeBadgeTone
  hasPendingChanges?: boolean
  selected?: boolean
}>()

defineEmits<{
  select: []
}>()

const iconKind = computed(() => resolveSubjectIconKind(props.subjectTag, props.subjectName, props.title))

const subjectIconComponent = computed(() => {
  switch (iconKind.value) {
    case 'math': return Sigma
    case 'chem': return FlaskConical
    case 'english': return BookOpen
    case 'cs': return Cpu
    case 'politics': return Landmark
    default: return Layers
  }
})

const iconTileClass = computed(() => {
  switch (iconKind.value) {
    case 'math':
      return 'bg-accent-subtle dark:bg-accent-dark-subtle text-accent dark:text-accent-dark'
    case 'chem':
      return 'bg-status-draft-bg dark:bg-dark-status-draft-bg text-status-draft-text dark:text-dark-status-draft-text'
    case 'english':
      return 'bg-status-mounted-bg dark:bg-dark-status-mounted-bg text-status-mounted-text dark:text-dark-status-mounted-text'
    case 'cs':
      return 'bg-status-unmounted-bg dark:bg-dark-status-unmounted-bg text-ink-primary dark:text-dark-ink-primary'
    case 'politics':
      return 'bg-status-draft-bg dark:bg-dark-status-draft-bg text-status-draft-text dark:text-dark-status-draft-text'
    default:
      return 'bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary'
  }
})

const summaryLine = computed(() => {
  if (props.summaryOverride) return props.summaryOverride
  return formatCartridgeCompactStats(props.stats) || '暂无内容统计'
})

const badgeClass = computed(() => {
  switch (props.badgeTone) {
    case 'mounted':
      return 'bg-status-mounted-bg dark:bg-dark-status-mounted-bg text-status-mounted-text dark:text-dark-status-mounted-text border-status-mounted-border dark:border-dark-status-mounted-border'
    case 'draft':
      return 'bg-status-draft-bg dark:bg-dark-status-draft-bg text-status-draft-text dark:text-dark-status-draft-text border-status-draft-border dark:border-dark-status-draft-border'
    default:
      return 'bg-status-unmounted-bg dark:bg-dark-status-unmounted-bg text-status-unmounted-text dark:text-dark-status-unmounted-text border-status-unmounted-border dark:border-dark-status-unmounted-border'
  }
})

const dotClass = computed(() => {
  const tone = props.dotTone || props.badgeTone
  if (tone === 'mounted') return 'bg-status-mounted-text dark:bg-dark-status-mounted-text'
  if (tone === 'draft') return 'bg-status-draft-text dark:bg-dark-status-draft-text'
  return 'bg-ink-muted dark:bg-dark-ink-muted'
})
</script>
