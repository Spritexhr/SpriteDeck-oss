<template>
  <section
    aria-label="卡带状态与今日专注"
    class="bg-surface-card dark:bg-dark-surface-card border border-border-subtle dark:border-dark-border-subtle rounded-xl divide-y divide-border-subtle dark:divide-dark-border-subtle"
  >
    <!-- 上半段：已插卡带 -->
    <div class="p-5 space-y-3">
      <div class="flex items-center justify-between gap-2">
        <div class="flex items-center gap-2 min-w-0">
          <Layers class="w-4 h-4 text-ink-secondary dark:text-dark-ink-secondary shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">已插卡带</h2>
          <span class="text-xs font-mono tabular-nums px-1.5 py-0.5 rounded bg-surface-inset dark:bg-dark-surface-inset text-ink-secondary dark:text-dark-ink-secondary leading-none">
            {{ mountedCount }}
          </span>
        </div>

        <router-link
          to="/cartridges"
          class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors shrink-0"
        >
          管理
        </router-link>
      </div>

      <div v-if="pendingUpdatesCount > 0">
        <router-link
          to="/cartridges"
          class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-xs font-medium bg-status-draft-bg text-status-draft-text border border-status-draft-border dark:bg-dark-status-draft-bg dark:text-dark-status-draft-text dark:border-dark-status-draft-border"
        >
          <span>{{ pendingUpdatesCount }} 张待升级</span>
        </router-link>
      </div>

      <ul v-if="visibleSlots.length > 0" class="space-y-1.5">
        <li v-for="slot in visibleSlots" :key="slot.slot_id">
          <router-link
            to="/cartridges"
            class="flex items-center justify-between gap-2 py-1 text-xs rounded hover:text-accent dark:hover:text-accent-dark transition-colors min-w-0"
          >
            <span class="truncate text-ink-primary dark:text-dark-ink-primary font-medium">{{ slot.title }}</span>
            <span class="font-mono tabular-nums text-ink-muted dark:text-dark-ink-muted shrink-0">
              v{{ slot.installed_version || '1.0' }}
            </span>
          </router-link>
        </li>
      </ul>

      <p v-else class="text-xs text-ink-muted dark:text-dark-ink-muted">
        未挂载学习卡带，可在卡带中心按需装入。
      </p>
    </div>

    <!-- 下半段：今日专注 -->
    <div class="p-5 space-y-2.5">
      <div class="flex items-center justify-between gap-2">
        <div class="flex items-center gap-2 min-w-0">
          <Timer class="w-4 h-4 text-ink-secondary dark:text-dark-ink-secondary shrink-0" :stroke-width="1.5" aria-hidden="true" />
          <h2 class="text-sm font-semibold text-ink-primary dark:text-dark-ink-primary">今日专注</h2>
        </div>

        <router-link
          to="/daily-log"
          class="text-xs font-medium text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary transition-colors shrink-0"
        >
          学习日志
        </router-link>
      </div>

      <div class="flex items-baseline justify-between gap-3">
        <span class="text-lg font-semibold font-mono tabular-nums text-ink-primary dark:text-dark-ink-primary">
          {{ durationLabel }}
        </span>
        <span class="text-xs text-ink-secondary dark:text-dark-ink-secondary font-mono tabular-nums shrink-0">
          已完成 {{ focusRoundsToday }} 轮
        </span>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Layers, Timer } from 'lucide-vue-next'
import type { CartridgeInstallSlot } from '@/types'
import { formatFocusDuration } from '@/utils/dashboardDisplay'

const props = defineProps<{
  mountedSlots: CartridgeInstallSlot[]
  mountedCount: number
  pendingUpdatesCount: number
  focusMinutesToday: number
  focusRoundsToday: number
}>()

const visibleSlots = computed(() =>
  props.mountedSlots.filter(slot => slot.is_mounted).slice(0, 2)
)

const durationLabel = computed(() => formatFocusDuration(props.focusMinutesToday))
</script>
