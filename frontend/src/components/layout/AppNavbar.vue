<template>
  <!-- 移动端专属紧凑顶栏：桌面端彻底无顶栏，释放画布纵向呼吸空间 -->
  <header class="flex sm:hidden h-11 px-4 items-center justify-between gap-3 shrink-0 bg-surface-canvas dark:bg-dark-surface-canvas border-b border-border-subtle dark:border-dark-border-subtle select-none z-30">
    <button
      type="button"
      @click="$emit('toggle-sidebar')"
      class="w-8 h-8 inline-flex items-center justify-center rounded-lg text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
      aria-label="展开导航菜单"
    >
      <Menu class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
    </button>

    <span class="font-serif text-[15px] font-medium text-ink-primary dark:text-dark-ink-primary tracking-[-0.015em] leading-none truncate">
      SpriteDeck
    </span>

    <button
      type="button"
      @click="$emit('open-search')"
      class="w-8 h-8 inline-flex items-center justify-center rounded-lg text-ink-secondary dark:text-dark-ink-secondary hover:text-ink-primary dark:hover:text-dark-ink-primary hover:bg-surface-inset dark:hover:bg-dark-surface-inset transition-colors"
      aria-label="全站快速检索"
    >
      <Search class="w-4 h-4" :stroke-width="1.5" aria-hidden="true" />
    </button>
  </header>
</template>

<script setup lang="ts">
import { Menu, Search } from 'lucide-vue-next'

defineProps<{
  isSidebarCollapsed?: boolean
}>()

defineEmits<{
  (e: 'toggle-sidebar'): void
  (e: 'toggle-collapse'): void
  (e: 'open-search'): void
}>()
</script>
