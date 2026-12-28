<template>
  <span
    class="inline-flex items-center px-2 py-0.5 rounded-md text-xs font-medium select-none transition-colors"
    :class="variantClasses"
  >
    <slot />
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  variant?: 'primary' | 'subject' | 'year' | 'calc' | 'choice' | 'fill' | 'judge' | 'concept' | 'trap' | 'method' | 'success' | 'warning' | 'danger' | 'neutral'
}>(), {
  variant: 'neutral',
})

const variantClasses = computed(() => {
  switch (props.variant) {
    case 'primary':
      return 'bg-accent-subtle text-accent dark:bg-accent-dark-subtle dark:text-accent-dark'
    case 'subject':
    case 'method':
    case 'calc':
    case 'choice':
    case 'fill':
      return 'bg-surface-inset text-ink-secondary dark:bg-dark-surface-inset dark:text-dark-ink-secondary'
    case 'year':
      return 'bg-surface-inset text-ink-primary dark:bg-dark-surface-inset dark:text-dark-ink-primary font-mono tabular-nums'
    case 'concept':
    case 'danger':
      return 'bg-danger-bg text-danger-text dark:bg-dark-danger-bg dark:text-dark-danger-text'
    case 'judge':
    case 'trap':
    case 'warning':
      return 'bg-status-draft-bg text-status-draft-text dark:bg-dark-status-draft-bg dark:text-dark-status-draft-text'
    case 'success':
      return 'bg-status-mounted-bg text-status-mounted-text dark:bg-dark-status-mounted-bg dark:text-dark-status-mounted-text'
    case 'neutral':
    default:
      return 'bg-surface-inset text-ink-secondary dark:bg-dark-surface-inset dark:text-dark-ink-secondary'
  }
})
</script>
